import uuid

import pytest
from sqlalchemy import select

from app.modules.quotation.enums import ActivityAction, QuotationStatus
from app.modules.quotation.models.quotation import Quotation
from app.modules.quotation.models.quotation_access_token import (
    QuotationAccessToken,
)
from app.modules.quotation.models.quotation_activity import QuotationActivity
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


async def _create_quotation(client, inquiry, quotation_payload) -> uuid.UUID:
    payload = quotation_payload()
    payload["inquiry_id"] = str(inquiry.id)

    response = await client.post(QUOTATIONS_URL, json=payload)
    assert response.status_code == 201, response.text

    quotation_id = uuid.UUID(response.json()["quotation_id"])

    version_response = await client.post(
        f"{QUOTATIONS_URL}/{quotation_id}/versions",
        json=_version_payload(),
    )
    assert version_response.status_code == 201, version_response.text

    return quotation_id


async def _create_active_token(
    client,
    db_session,
    quotation_id: uuid.UUID,
) -> uuid.UUID:
    quotation = await db_session.get(Quotation, quotation_id)
    assert quotation is not None

    quotation.status = QuotationStatus.SENT
    await db_session.commit()

    response = await client.post(
        f"{QUOTATIONS_URL}/{quotation_id}/access-tokens",
    )
    assert response.status_code == 201, response.text

    return uuid.UUID(response.json()["token_id"])


class TestRevokeAllQuotationAccessTokens:
    async def test_revoke_all_active_tokens_success(
        self,
        client,
        db_session,
        inquiry,
        quotation_payload,
    ):
        quotation_id = await _create_quotation(
            client,
            inquiry,
            quotation_payload,
        )

        token_ids = {
            await _create_active_token(client, db_session, quotation_id)
            for _ in range(3)
        }

        response = await client.delete(
            f"{QUOTATIONS_URL}/{quotation_id}/access-tokens",
        )

        assert response.status_code == 204

        result = await db_session.execute(
            select(QuotationAccessToken).where(
                QuotationAccessToken.quotation_id == quotation_id,
            )
        )
        tokens = result.scalars().all()

        assert len(tokens) == 3
        assert {token.id for token in tokens} == token_ids
        assert all(token.revoked_at is not None for token in tokens)

        activities = await db_session.execute(
            select(QuotationActivity).where(
                QuotationActivity.quotation_id == quotation_id,
                QuotationActivity.action == ActivityAction.TOKEN_REVOKED,
            )
        )
        activity = activities.scalar_one()

        assert activity.metadata_ == {"revoked_tokens": 3}

    async def test_revoke_all_when_no_active_tokens(
        self,
        client,
        db_session,
        inquiry,
        quotation_payload,
    ):
        quotation_id = await _create_quotation(
            client,
            inquiry,
            quotation_payload,
        )

        response = await client.delete(
            f"{QUOTATIONS_URL}/{quotation_id}/access-tokens",
        )

        assert response.status_code == 204

        activities = await db_session.execute(
            select(QuotationActivity).where(
                QuotationActivity.quotation_id == quotation_id,
                QuotationActivity.action == ActivityAction.TOKEN_REVOKED,
            )
        )
        activity = activities.scalar_one()

        assert activity.metadata_ == {"revoked_tokens": 0}

    async def test_revoke_all_preserves_previously_revoked_tokens(
        self,
        client,
        db_session,
        inquiry,
        quotation_payload,
    ):
        quotation_id = await _create_quotation(
            client,
            inquiry,
            quotation_payload,
        )

        first_token_id = await _create_active_token(
            client,
            db_session,
            quotation_id,
        )
        second_token_id = await _create_active_token(
            client,
            db_session,
            quotation_id,
        )

        revoke_response = await client.delete(
            f"{QUOTATIONS_URL}/{quotation_id}/access-tokens/{first_token_id}",
        )
        assert revoke_response.status_code == 204

        response = await client.delete(
            f"{QUOTATIONS_URL}/{quotation_id}/access-tokens",
        )

        assert response.status_code == 204

        first_token = await db_session.get(
            QuotationAccessToken,
            first_token_id,
        )
        second_token = await db_session.get(
            QuotationAccessToken,
            second_token_id,
        )

        assert first_token is not None
        assert second_token is not None
        assert first_token.revoked_at is not None
        assert second_token.revoked_at is not None

        activities = await db_session.execute(
            select(QuotationActivity).where(
                QuotationActivity.quotation_id == quotation_id,
                QuotationActivity.action == ActivityAction.TOKEN_REVOKED,
            )
        )
        assert len(activities.scalars().all()) == 2

    async def test_revoke_all_quotation_not_found(self, client):
        quotation_id = uuid.uuid4()

        response = await client.delete(
            f"{QUOTATIONS_URL}/{quotation_id}/access-tokens",
        )

        assert response.status_code == 404
        assert response.json()["error"]["code"] == "QUOTATION_NOT_FOUND"

    async def test_revoke_all_deleted_quotation_not_found(
        self,
        client,
        inquiry,
        quotation_payload,
    ):
        quotation_id = await _create_quotation(
            client,
            inquiry,
            quotation_payload,
        )

        delete_response = await client.delete(
            f"{QUOTATIONS_URL}/{quotation_id}",
        )
        assert delete_response.status_code == 204

        response = await client.delete(
            f"{QUOTATIONS_URL}/{quotation_id}/access-tokens",
        )

        assert response.status_code == 404
        assert response.json()["error"]["code"] == "QUOTATION_NOT_FOUND"

    async def test_revoke_all_requires_authentication(self, anonymous_client):
        response = await anonymous_client.delete(
            f"{QUOTATIONS_URL}/{uuid.uuid4()}/access-tokens",
        )

        assert response.status_code == 401

    async def test_revoke_all_does_not_revoke_tokens_from_other_quotations(
        self,
        client,
        db_session,
        inquiry,
        quotation_payload,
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

        first_token_id = await _create_active_token(
            client,
            db_session,
            first_quotation_id,
        )
        second_token_id = await _create_active_token(
            client,
            db_session,
            second_quotation_id,
        )

        response = await client.delete(
            f"{QUOTATIONS_URL}/{first_quotation_id}/access-tokens",
        )

        assert response.status_code == 204

        first_token = await db_session.get(
            QuotationAccessToken,
            first_token_id,
        )
        second_token = await db_session.get(
            QuotationAccessToken,
            second_token_id,
        )

        assert first_token is not None
        assert second_token is not None
        assert first_token.revoked_at is not None
        assert second_token.revoked_at is None
