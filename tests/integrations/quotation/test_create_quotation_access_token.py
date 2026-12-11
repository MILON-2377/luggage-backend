import re
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.quotation.enums import QuotationStatus
from app.modules.quotation.models.quotation import Quotation
from app.modules.quotation.models.quotation_access_token import (
    QuotationAccessToken,
)

from .conftest import QUOTATIONS_URL

pytestmark = pytest.mark.asyncio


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


class TestCreateQuotationAccessToken:
    async def _create_quotation(
        self,
        client: AsyncClient,
        inquiry,
        payload_factory,
    ) -> uuid.UUID:
        payload = payload_factory()
        payload["inquiry_id"] = str(inquiry.id)

        response = await client.post(
            QUOTATIONS_URL,
            json=payload,
        )
        assert response.status_code == 201

        quotation_id = uuid.UUID(response.json()["quotation_id"])

        version_response = await client.post(
            f"{QUOTATIONS_URL}/{quotation_id}/versions",
            json=_version_payload(),
        )
        assert version_response.status_code == 201

        return quotation_id

    async def _set_quotation_sent(
        self,
        db_session: AsyncSession,
        quotation_id: uuid.UUID,
    ) -> None:
        quotation = await db_session.get(Quotation, quotation_id)
        assert quotation is not None
        assert quotation.current_version_id is not None

        quotation.status = QuotationStatus.SENT
        await db_session.commit()

    async def test_create_access_token_success(
        self,
        client: AsyncClient,
        inquiry,
        quotation_payload,
        db_session: AsyncSession,
    ):
        quotation_id = await self._create_quotation(
            client,
            inquiry,
            quotation_payload,
        )

        await self._set_quotation_sent(db_session, quotation_id)

        response = await client.post(f"{QUOTATIONS_URL}/{quotation_id}/access-tokens")

        assert response.status_code == 201
        body = response.json()

        assert body["quotation_id"] == str(quotation_id)
        assert uuid.UUID(body["token_id"])
        assert isinstance(body["access_token"], str)
        assert len(body["access_token"]) > 0
        assert body["created_at"] is not None
        assert body["expires_at"] is not None

        expires_at = datetime.fromisoformat(body["expires_at"].replace("Z", "+00:00"))
        created_at = datetime.fromisoformat(body["created_at"].replace("Z", "+00:00"))

        assert expires_at > created_at

        result = await db_session.execute(
            select(QuotationAccessToken).where(
                QuotationAccessToken.id == uuid.UUID(body["token_id"])
            )
        )
        access_token = result.scalar_one()

        assert access_token.quotation_id == quotation_id
        assert access_token.token_hash != body["access_token"]
        assert re.fullmatch(r"[a-f0-9]{64}", access_token.token_hash)
        assert access_token.revoked_at is None
        assert "token_hash" not in body

    async def test_create_access_token_quotation_not_found(
        self,
        client: AsyncClient,
    ):
        response = await client.post(f"{QUOTATIONS_URL}/{uuid.uuid4()}/access-tokens")

        assert response.status_code == 404

    async def test_create_access_token_invalid_quotation_status(
        self,
        client: AsyncClient,
        inquiry,
        quotation_payload,
    ):
        quotation_id = await self._create_quotation(
            client,
            inquiry,
            quotation_payload,
        )

        response = await client.post(f"{QUOTATIONS_URL}/{quotation_id}/access-tokens")

        assert response.status_code == 409

    async def test_create_access_token_deleted_quotation_not_found(
        self,
        client: AsyncClient,
        inquiry,
        quotation_payload,
    ):
        quotation_id = await self._create_quotation(
            client,
            inquiry,
            quotation_payload,
        )

        delete_response = await client.delete(f"{QUOTATIONS_URL}/{quotation_id}")
        assert delete_response.status_code == 204

        response = await client.post(f"{QUOTATIONS_URL}/{quotation_id}/access-tokens")

        assert response.status_code == 404

    async def test_create_access_token_requires_authentication(
        self,
        anonymous_client: AsyncClient,
    ):
        response = await anonymous_client.post(
            f"{QUOTATIONS_URL}/{uuid.uuid4()}/access-tokens"
        )

        assert response.status_code in (401, 403)

    async def test_create_access_token_rejects_expired_quotation(
        self,
        client: AsyncClient,
        inquiry,
        quotation_payload,
        db_session: AsyncSession,
    ):
        quotation_id = await self._create_quotation(
            client,
            inquiry,
            quotation_payload,
        )
        await self._set_quotation_sent(db_session, quotation_id)

        quotation = await db_session.get(Quotation, quotation_id)
        assert quotation is not None

        now = datetime.now(UTC)
        quotation.created_at = now - timedelta(days=10)
        quotation.valid_until = now - timedelta(days=1)
        await db_session.commit()

        response = await client.post(f"{QUOTATIONS_URL}/{quotation_id}/access-tokens")

        assert response.status_code == 422
        assert response.json()["error"]["code"] == "QUOTATION_INVALID_VALID_UNTIL"

    async def test_create_access_token_expiry_capped_by_quotation_validity(
        self,
        client: AsyncClient,
        inquiry,
        quotation_payload,
        db_session: AsyncSession,
    ):
        quotation_id = await self._create_quotation(
            client,
            inquiry,
            quotation_payload,
        )
        await self._set_quotation_sent(db_session, quotation_id)

        quotation = await db_session.get(Quotation, quotation_id)
        assert quotation is not None

        valid_until = datetime.now(UTC) + timedelta(days=2)
        quotation.valid_until = valid_until
        await db_session.commit()

        response = await client.post(f"{QUOTATIONS_URL}/{quotation_id}/access-tokens")

        assert response.status_code == 201

        expires_at = datetime.fromisoformat(
            response.json()["expires_at"].replace("Z", "+00:00")
        )

        assert expires_at == valid_until

    async def test_create_multiple_active_access_tokens(
        self,
        client: AsyncClient,
        inquiry,
        quotation_payload,
        db_session: AsyncSession,
    ):
        quotation_id = await self._create_quotation(
            client,
            inquiry,
            quotation_payload,
        )
        await self._set_quotation_sent(db_session, quotation_id)

        first_response = await client.post(
            f"{QUOTATIONS_URL}/{quotation_id}/access-tokens"
        )
        assert first_response.status_code == 201

        second_response = await client.post(
            f"{QUOTATIONS_URL}/{quotation_id}/access-tokens"
        )
        assert second_response.status_code == 201

        first_token_id = uuid.UUID(first_response.json()["token_id"])
        second_token_id = uuid.UUID(second_response.json()["token_id"])

        assert first_token_id != second_token_id

        result = await db_session.execute(
            select(QuotationAccessToken).where(
                QuotationAccessToken.quotation_id == quotation_id,
                QuotationAccessToken.revoked_at.is_(None),
            )
        )
        active_tokens = list(result.scalars().all())

        assert len(active_tokens) == 2
        assert {token.id for token in active_tokens} == {
            first_token_id,
            second_token_id,
        }
