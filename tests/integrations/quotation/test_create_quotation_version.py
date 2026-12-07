import uuid
from decimal import Decimal

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.quotation.enums import QuotationStatus
from app.modules.quotation.models.quotation import Quotation
from app.modules.quotation.models.quotation_item import QuotationItem
from app.modules.quotation.models.quotation_version import QuotationVersion

from .conftest import QUOTATIONS_URL

pytestmark = pytest.mark.asyncio


def _version_url(quotation_id: uuid.UUID | str) -> str:
    return f"{QUOTATIONS_URL}/{quotation_id}/versions"


def _current_version_url(quotation_id: uuid.UUID | str) -> str:
    return f"{QUOTATIONS_URL}/{quotation_id}/versions/current"


def _version_payload(**overrides) -> dict:
    payload = {
        "discount_amount": "3.00",
        "shipping_cost": "2.00",
        "tax_amount": "1.00",
        "currency": "USD",
        "payment_terms": "50% deposit, 50% before shipment",
        "delivery_terms": "Delivery within 30 days",
        "notes": "Test quotation version",
        "items": [
            {
                "product_name": "Travel Bag",
                "product_code": "BAG-001",
                "description": "Premium travel bag",
                "quantity": 2,
                "unit_price": "10.00",
                "discount_amount": "2.00",
                "specifications": {"material": "Polyester"},
            }
        ],
    }
    payload.update(overrides)
    return payload


async def _create_quotation(
    client: AsyncClient,
    inquiry_id: uuid.UUID,
) -> uuid.UUID:
    response = await client.post(
        QUOTATIONS_URL,
        json={"inquiry_id": str(inquiry_id)},
    )
    assert response.status_code == 201
    return uuid.UUID(response.json()["quotation_id"])


async def _get_quotation(
    db_session: AsyncSession,
    quotation_id: uuid.UUID,
) -> Quotation | None:
    result = await db_session.execute(
        select(Quotation).where(Quotation.id == quotation_id),
    )
    return result.scalar_one_or_none()


def _error_code(response) -> str:
    return response.json()["error"]["code"]


class TestCreateQuotationVersionSuccess:
    async def test_create_version_with_items(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        inquiry,
    ):
        quotation_id = await _create_quotation(client, inquiry.id)

        response = await client.post(
            _version_url(quotation_id),
            json=_version_payload(),
        )

        assert response.status_code == 201

        data = response.json()
        assert data["quotation_id"] == str(quotation_id)
        assert data["version_number"] == 1
        assert data["subtotal"] == "18.00"
        assert data["discount_amount"] == "3.00"
        assert data["shipping_cost"] == "2.00"
        assert data["tax_amount"] == "1.00"
        assert data["total_amount"] == "18.00"
        assert data["currency"] == "USD"

        version_id = uuid.UUID(data["version_id"])

        version = await db_session.get(QuotationVersion, version_id)
        assert version is not None
        assert version.quotation_id == quotation_id

        item_result = await db_session.execute(
            select(QuotationItem).where(
                QuotationItem.quotation_version_id == version_id,
            ),
        )
        items = list(item_result.scalars().all())

        assert len(items) == 1
        assert items[0].product_name == "Travel Bag"
        assert items[0].quantity == 2
        assert items[0].unit_price == Decimal("10.00")
        assert items[0].discount_amount == Decimal("2.00")
        assert items[0].total_price == Decimal("18.00")
        assert items[0].specifications == {"material": "Polyester"}

        quotation = await _get_quotation(db_session, quotation_id)
        assert quotation is not None
        assert quotation.current_version_id == version_id

    async def test_create_second_version_increments_version_number(
        self,
        client: AsyncClient,
        inquiry,
    ):
        quotation_id = await _create_quotation(client, inquiry.id)

        first_response = await client.post(
            _version_url(quotation_id),
            json=_version_payload(),
        )
        assert first_response.status_code == 201
        assert first_response.json()["version_number"] == 1

        second_response = await client.post(
            _version_url(quotation_id),
            json=_version_payload(notes="Updated quotation"),
        )

        assert second_response.status_code == 201
        assert second_response.json()["version_number"] == 2


class TestCreateQuotationVersionBusinessRules:
    async def test_quotation_not_found(
        self,
        client: AsyncClient,
    ):
        response = await client.post(
            _version_url(uuid.uuid4()),
            json=_version_payload(),
        )

        assert response.status_code == 404
        assert _error_code(response) == "QUOTATION_NOT_FOUND"

    async def test_reject_version_for_non_draft_quotation(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        inquiry,
    ):
        quotation_id = await _create_quotation(client, inquiry.id)

        quotation = await _get_quotation(db_session, quotation_id)
        assert quotation is not None

        quotation.status = QuotationStatus.CANCELLED
        await db_session.commit()

        response = await client.post(
            _version_url(quotation_id),
            json=_version_payload(),
        )

        assert response.status_code == 409
        assert _error_code(response) == "QUOTATION_INVALID_STATUS"


class TestCreateQuotationVersionRequestValidation:
    async def test_missing_items(
        self,
        client: AsyncClient,
        inquiry,
    ):
        quotation_id = await _create_quotation(client, inquiry.id)

        payload = _version_payload()
        payload.pop("items")

        response = await client.post(
            _version_url(quotation_id),
            json=payload,
        )

        assert response.status_code == 422

    async def test_empty_items(
        self,
        client: AsyncClient,
        inquiry,
    ):
        quotation_id = await _create_quotation(client, inquiry.id)

        response = await client.post(
            _version_url(quotation_id),
            json=_version_payload(items=[]),
        )

        assert response.status_code == 422

    async def test_reject_zero_quantity(
        self,
        client: AsyncClient,
        inquiry,
    ):
        quotation_id = await _create_quotation(client, inquiry.id)

        response = await client.post(
            _version_url(quotation_id),
            json=_version_payload(
                items=[
                    {
                        "product_name": "Travel Bag",
                        "quantity": 0,
                        "unit_price": "10.00",
                    }
                ],
            ),
        )

        assert response.status_code == 422

    async def test_reject_item_discount_exceeding_line_total(
        self,
        client: AsyncClient,
        inquiry,
    ):
        quotation_id = await _create_quotation(client, inquiry.id)

        response = await client.post(
            _version_url(quotation_id),
            json=_version_payload(
                discount_amount="0.00",
                items=[
                    {
                        "product_name": "Travel Bag",
                        "quantity": 1,
                        "unit_price": "10.00",
                        "discount_amount": "11.00",
                    }
                ],
            ),
        )

        assert response.status_code == 422

    async def test_reject_variant_without_product(
        self,
        client: AsyncClient,
        inquiry,
    ):
        quotation_id = await _create_quotation(client, inquiry.id)

        response = await client.post(
            _version_url(quotation_id),
            json=_version_payload(
                items=[
                    {
                        "product_variant_id": str(uuid.uuid4()),
                        "product_name": "Travel Bag",
                        "quantity": 1,
                        "unit_price": "10.00",
                    }
                ],
            ),
        )

        assert response.status_code == 422


class TestCreateQuotationVersionAuthentication:
    async def test_requires_authentication(
        self,
        anonymous_client: AsyncClient,
        inquiry,
    ):
        response = await anonymous_client.post(
            _version_url(uuid.uuid4()),
            json=_version_payload(),
        )

        assert response.status_code in (401, 403)


class TestUpdateQuotationVersionSuccess:
    async def test_update_current_version_and_replace_items(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        inquiry,
    ):
        quotation_id = await _create_quotation(client, inquiry.id)

        create_response = await client.post(
            _version_url(quotation_id),
            json=_version_payload(),
        )
        assert create_response.status_code == 201

        original_version_id = create_response.json()["version_id"]

        updated_payload = _version_payload(
            discount_amount="5.00",
            shipping_cost="4.00",
            tax_amount="2.00",
            payment_terms="Full payment before shipment",
            delivery_terms="Delivery within 45 days",
            notes="Revised quotation",
            items=[
                {
                    "product_name": "Business Backpack",
                    "product_code": "BAG-002",
                    "description": "Water-resistant backpack",
                    "quantity": 3,
                    "unit_price": "20.00",
                    "discount_amount": "5.00",
                    "specifications": {"material": "Nylon"},
                },
                {
                    "product_name": "Travel Pouch",
                    "quantity": 2,
                    "unit_price": "5.00",
                    "discount_amount": "0.00",
                },
            ],
        )

        response = await client.put(
            _current_version_url(quotation_id),
            json=updated_payload,
        )

        assert response.status_code == 200

        data = response.json()
        assert data["quotation_id"] == str(quotation_id)
        assert data["version_id"] == original_version_id
        assert data["version_number"] == 1
        assert data["subtotal"] == "65.00"
        assert data["discount_amount"] == "5.00"
        assert data["shipping_cost"] == "4.00"
        assert data["tax_amount"] == "2.00"
        assert data["total_amount"] == "66.00"
        assert data["currency"] == "USD"

        version = await db_session.get(
            QuotationVersion,
            uuid.UUID(original_version_id),
        )
        assert version is not None
        assert version.subtotal == Decimal("65.00")
        assert version.payment_terms == "Full payment before shipment"
        assert version.delivery_terms == "Delivery within 45 days"
        assert version.notes == "Revised quotation"

        item_result = await db_session.execute(
            select(QuotationItem).where(
                QuotationItem.quotation_version_id == uuid.UUID(original_version_id),
            ),
        )
        items = list(item_result.scalars().all())

        assert len(items) == 2
        assert {item.product_name for item in items} == {
            "Business Backpack",
            "Travel Pouch",
        }

        quotation = await _get_quotation(db_session, quotation_id)
        assert quotation is not None
        assert quotation.current_version_id == uuid.UUID(original_version_id)


class TestUpdateQuotationVersionBusinessRules:
    async def test_quotation_not_found(
        self,
        client: AsyncClient,
    ):
        response = await client.put(
            _current_version_url(uuid.uuid4()),
            json=_version_payload(),
        )

        assert response.status_code == 404
        assert _error_code(response) == "QUOTATION_NOT_FOUND"

    async def test_current_version_not_found(
        self,
        client: AsyncClient,
        inquiry,
    ):
        quotation_id = await _create_quotation(client, inquiry.id)

        response = await client.put(
            _current_version_url(quotation_id),
            json=_version_payload(),
        )

        assert response.status_code == 404
        assert _error_code(response) == "QUOTATION_VERSION_NOT_FOUND"

    async def test_reject_update_for_non_draft_quotation(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        inquiry,
    ):
        quotation_id = await _create_quotation(client, inquiry.id)

        create_response = await client.post(
            _version_url(quotation_id),
            json=_version_payload(),
        )
        assert create_response.status_code == 201

        quotation = await _get_quotation(db_session, quotation_id)
        assert quotation is not None

        quotation.status = QuotationStatus.CANCELLED
        await db_session.commit()

        response = await client.put(
            _current_version_url(quotation_id),
            json=_version_payload(),
        )

        assert response.status_code == 409
        assert _error_code(response) == "QUOTATION_INVALID_STATUS"

    async def test_reject_version_discount_exceeding_subtotal(
        self,
        client: AsyncClient,
        inquiry,
    ):
        quotation_id = await _create_quotation(client, inquiry.id)

        create_response = await client.post(
            _version_url(quotation_id),
            json=_version_payload(),
        )
        assert create_response.status_code == 201

        response = await client.put(
            _current_version_url(quotation_id),
            json=_version_payload(discount_amount="19.00"),
        )

        assert response.status_code == 422
        assert _error_code(response) == "QUOTATION_VERSION_DISCOUNT_EXCEEDED"


class TestUpdateQuotationVersionRequestValidation:
    async def test_reject_empty_items(
        self,
        client: AsyncClient,
        inquiry,
    ):
        quotation_id = await _create_quotation(client, inquiry.id)

        response = await client.put(
            _current_version_url(quotation_id),
            json=_version_payload(items=[]),
        )

        assert response.status_code == 422

    async def test_reject_invalid_item_quantity(
        self,
        client: AsyncClient,
        inquiry,
    ):
        quotation_id = await _create_quotation(client, inquiry.id)

        response = await client.put(
            _current_version_url(quotation_id),
            json=_version_payload(
                items=[
                    {
                        "product_name": "Travel Bag",
                        "quantity": 0,
                        "unit_price": "10.00",
                    }
                ],
            ),
        )

        assert response.status_code == 422


class TestUpdateQuotationVersionAuthentication:
    async def test_requires_authentication(
        self,
        anonymous_client: AsyncClient,
    ):
        response = await anonymous_client.put(
            _current_version_url(uuid.uuid4()),
            json=_version_payload(),
        )

        assert response.status_code in (401, 403)
