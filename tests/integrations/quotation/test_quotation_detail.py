import uuid
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.authentication.models import AdminUser
from app.modules.inquiry.models.inquiry import Inquiry
from app.modules.quotation.enums import QuotationStatus
from app.modules.quotation.models.quotation import Quotation
from app.modules.quotation.models.quotation_item import QuotationItem
from app.modules.quotation.models.quotation_version import QuotationVersion

from .conftest import QUOTATIONS_URL

pytestmark = pytest.mark.asyncio


async def _create_quotation(
    db_session: AsyncSession,
    admin: AdminUser,
    inquiry: Inquiry,
) -> Quotation:
    quotation = Quotation(
        id=uuid.uuid4(),
        inquiry_id=inquiry.id,
        quotation_number=f"QT-TEST-{uuid.uuid4().hex[:12].upper()}",
        status=QuotationStatus.DRAFT,
        created_by=admin.id,
        updated_by=admin.id,
    )

    db_session.add(quotation)
    await db_session.commit()

    return quotation


class TestGetQuotationDetailSuccess:
    async def test_gets_draft_quotation_without_version(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        admin: AdminUser,
        inquiry: Inquiry,
    ) -> None:
        quotation = await _create_quotation(db_session, admin, inquiry)

        response = await client.get(f"{QUOTATIONS_URL}/{quotation.id}")

        assert response.status_code == 200

        data = response.json()

        assert data["quotation_id"] == str(quotation.id)
        assert data["quotation_number"] == quotation.quotation_number
        assert data["status"] == QuotationStatus.DRAFT.value
        assert data["valid_until"] is None
        assert data["current_version"] is None

        assert data["inquiry"] == {
            "inquiry_id": str(inquiry.id),
            "inquiry_number": inquiry.inquiry_number,
            "customer_name": inquiry.customer_name,
            "company_name": inquiry.company_name,
            "email": inquiry.email,
            "phone": inquiry.phone,
            "country": inquiry.country,
            "subject": inquiry.subject,
            "message": inquiry.message,
        }

        assert "created_at" in data
        assert "updated_at" in data

    async def test_gets_quotation_with_current_version_and_items(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        admin: AdminUser,
        inquiry: Inquiry,
    ) -> None:
        quotation = await _create_quotation(db_session, admin, inquiry)

        version = QuotationVersion(
            id=uuid.uuid4(),
            quotation_id=quotation.id,
            version_number=1,
            subtotal=Decimal("200.00"),
            discount_amount=Decimal("10.00"),
            shipping_cost=Decimal("15.00"),
            tax_amount=Decimal("5.00"),
            total_amount=Decimal("210.00"),
            currency="USD",
            payment_terms="50% deposit, 50% before shipment",
            delivery_terms="FOB Guangzhou",
            notes="Initial quotation",
            created_by=admin.id,
        )

        item = QuotationItem(
            id=uuid.uuid4(),
            quotation_version_id=version.id,
            product_name="Travel Luggage",
            product_code="LUG-001",
            description="Premium travel luggage",
            quantity=2,
            unit_price=Decimal("100.00"),
            discount_amount=Decimal("10.00"),
            total_price=Decimal("190.00"),
            specifications={"color": "Black"},
        )

        db_session.add_all([version, item])
        await db_session.commit()

        quotation.current_version_id = version.id
        await db_session.commit()

        response = await client.get(f"{QUOTATIONS_URL}/{quotation.id}")

        assert response.status_code == 200

        data = response.json()
        current_version = data["current_version"]

        assert current_version is not None
        assert current_version["version_id"] == str(version.id)
        assert current_version["version_number"] == 1
        assert Decimal(current_version["subtotal"]) == Decimal("200.00")
        assert Decimal(current_version["discount_amount"]) == Decimal("10.00")
        assert Decimal(current_version["shipping_cost"]) == Decimal("15.00")
        assert Decimal(current_version["tax_amount"]) == Decimal("5.00")
        assert Decimal(current_version["total_amount"]) == Decimal("210.00")
        assert current_version["currency"] == "USD"
        assert current_version["payment_terms"] == "50% deposit, 50% before shipment"
        assert current_version["delivery_terms"] == "FOB Guangzhou"
        assert current_version["notes"] == "Initial quotation"

        assert len(current_version["items"]) == 1

        item_data = current_version["items"][0]

        assert item_data == {
            "item_id": str(item.id),
            "product_id": None,
            "product_variant_id": None,
            "product_name": "Travel Luggage",
            "product_code": "LUG-001",
            "description": "Premium travel luggage",
            "quantity": 2,
            "unit_price": "100.00",
            "discount_amount": "10.00",
            "total_price": "190.00",
            "specifications": {"color": "Black"},
        }


class TestGetQuotationDetailBusinessRules:
    async def test_quotation_not_found(
        self,
        client: AsyncClient,
    ) -> None:
        response = await client.get(f"{QUOTATIONS_URL}/{uuid.uuid4()}")

        assert response.status_code == 404
        assert response.json()["error"]["code"] == "QUOTATION_NOT_FOUND"

    async def test_soft_deleted_quotation_not_found(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        admin: AdminUser,
        inquiry: Inquiry,
    ) -> None:
        quotation = await _create_quotation(db_session, admin, inquiry)

        quotation.deleted_at = datetime.now(UTC)
        await db_session.commit()

        response = await client.get(f"{QUOTATIONS_URL}/{quotation.id}")

        assert response.status_code == 404
        assert response.json()["error"]["code"] == "QUOTATION_NOT_FOUND"


class TestGetQuotationDetailRequestValidation:
    async def test_invalid_quotation_id(
        self,
        client: AsyncClient,
    ) -> None:
        response = await client.get(f"{QUOTATIONS_URL}/not-a-uuid")

        assert response.status_code == 422


class TestGetQuotationDetailAuthentication:
    async def test_requires_authentication(
        self,
        anonymous_client: AsyncClient,
        admin: AdminUser,
        inquiry: Inquiry,
        db_session: AsyncSession,
    ) -> None:
        quotation = await _create_quotation(db_session, admin, inquiry)

        response = await anonymous_client.get(
            f"{QUOTATIONS_URL}/{quotation.id}",
        )

        assert response.status_code == 401