import uuid

from httpx import AsyncClient
from sqlalchemy import select

from app.modules.quotation.enums import (
    ActivityAction,
    QuotationStatus,
)
from app.modules.quotation.models import (
    Quotation,
    QuotationAccessToken,
    QuotationActivity,
)
from tests.integrations.admin.quotation.conftest import QUOTATIONS_URL


def _version_payload() -> dict:
    return {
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


async def _create_quotation(
    client: AsyncClient,
    inquiry,
    payload_factory,
) -> uuid.UUID:
    payload = payload_factory()
    payload["inquiry_id"] = str(inquiry.id)

    response = await client.post(QUOTATIONS_URL, json=payload)
    assert response.status_code == 201

    quotation_id = uuid.UUID(response.json()["quotation_id"])

    version_response = await client.post(
        f"{QUOTATIONS_URL}/{quotation_id}/versions",
        json=_version_payload(),
    )
    assert version_response.status_code == 201

    return quotation_id


async def _create_active_token(
    client: AsyncClient,
    db_session,
    quotation_id: uuid.UUID,
) -> uuid.UUID:
    quotation = await db_session.get(Quotation, quotation_id)
    assert quotation is not None
    assert quotation.current_version_id is not None

    quotation.status = QuotationStatus.SENT
    await db_session.commit()

    response = await client.post(f"{QUOTATIONS_URL}/{quotation_id}/access-tokens")
    assert response.status_code == 201

    return uuid.UUID(response.json()["token_id"])


class TestRevokeQuotationAccessToken:
    async def test_revoke_access_token_success(
        self,
        client,
        inquiry,
        quotation_payload,
        db_session,
    ):
        quotation_id = await _create_quotation(
            client,
            inquiry,
            quotation_payload,
        )
        token_id = await _create_active_token(
            client,
            db_session,
            quotation_id,
        )

        response = await client.delete(
            f"{QUOTATIONS_URL}/{quotation_id}/access-tokens/{token_id}"
        )

        assert response.status_code == 204

        token = await db_session.get(QuotationAccessToken, token_id)
        assert token is not None
        assert token.revoked_at is not None

        activities = await db_session.scalars(
            select(QuotationActivity).where(
                QuotationActivity.quotation_id == quotation_id,
                QuotationActivity.action == ActivityAction.TOKEN_REVOKED,
            )
        )
        assert len(list(activities)) == 1

    async def test_revoke_access_token_quotation_not_found(
        self,
        client,
    ):
        quotation_id = uuid.uuid4()
        token_id = uuid.uuid4()

        response = await client.delete(
            f"{QUOTATIONS_URL}/{quotation_id}/access-tokens/{token_id}"
        )

        assert response.status_code == 404
        assert response.json()["error"]["code"] == "QUOTATION_NOT_FOUND"

    async def test_revoke_access_token_not_found(
        self,
        client,
        inquiry,
        quotation_payload,
        db_session,
    ):
        quotation_id = await _create_quotation(
            client,
            inquiry,
            quotation_payload,
        )
        await _create_active_token(client, db_session, quotation_id)

        response = await client.delete(
            f"{QUOTATIONS_URL}/{quotation_id}/access-tokens/{uuid.uuid4()}"
        )

        assert response.status_code == 404
        assert response.json()["error"]["code"] == "QUOTATION_ACCESS_TOKEN_NOT_FOUND"

    async def test_revoke_token_belonging_to_another_quotation(
        self,
        client,
        inquiry,
        quotation_payload,
        db_session,
    ):
        first_quotation_id = await _create_quotation(
            client,
            inquiry,
            quotation_payload,
        )
        second_quotation_id = await _create_quotation(
            client,
            inquiry,
            quotation_payload,
        )

        token_id = await _create_active_token(
            client,
            db_session,
            first_quotation_id,
        )

        response = await client.delete(
            f"{QUOTATIONS_URL}/{second_quotation_id}/access-tokens/{token_id}"
        )

        assert response.status_code == 404
        assert response.json()["error"]["code"] == "QUOTATION_ACCESS_TOKEN_NOT_FOUND"

        token = await db_session.get(QuotationAccessToken, token_id)
        assert token is not None
        assert token.revoked_at is None

    async def test_revoke_already_revoked_token(
        self,
        client,
        inquiry,
        quotation_payload,
        db_session,
    ):
        quotation_id = await _create_quotation(
            client,
            inquiry,
            quotation_payload,
        )
        token_id = await _create_active_token(
            client,
            db_session,
            quotation_id,
        )

        first_response = await client.delete(
            f"{QUOTATIONS_URL}/{quotation_id}/access-tokens/{token_id}"
        )
        assert first_response.status_code == 204

        second_response = await client.delete(
            f"{QUOTATIONS_URL}/{quotation_id}/access-tokens/{token_id}"
        )

        assert second_response.status_code == 404
        assert (
            second_response.json()["error"]["code"]
            == "QUOTATION_ACCESS_TOKEN_NOT_FOUND"
        )

    async def test_revoke_access_token_deleted_quotation(
        self,
        client,
        inquiry,
        quotation_payload,
        db_session,
    ):
        quotation_id = await _create_quotation(
            client,
            inquiry,
            quotation_payload,
        )
        token_id = await _create_active_token(
            client,
            db_session,
            quotation_id,
        )

        delete_response = await client.delete(f"{QUOTATIONS_URL}/{quotation_id}")
        assert delete_response.status_code == 204

        response = await client.delete(
            f"{QUOTATIONS_URL}/{quotation_id}/access-tokens/{token_id}"
        )

        assert response.status_code == 404
        assert response.json()["error"]["code"] == "QUOTATION_NOT_FOUND"

    async def test_revoke_access_token_requires_authentication(
        self,
        anonymous_client,
    ):
        response = await anonymous_client.delete(
            f"{QUOTATIONS_URL}/{uuid.uuid4()}/access-tokens/{uuid.uuid4()}"
        )

        assert response.status_code == 401
