import uuid

import pytest
from httpx import AsyncClient

from app.modules.quotation.models.quotation_access_token import (
    QuotationAccessToken,
)


class TestGetQuotationAccessTokens:
    async def _create_quotation(self, client, inquiry, payload_factory):
        payload = payload_factory()
        payload["inquiry_id"] = str(inquiry.id)

        response = await client.post("/api/v1/admin/quotations", json=payload)

        assert response.status_code == 201
        return response.json()

    async def _create_access_token(
        self,
        client: AsyncClient,
        quotation_id: uuid.UUID,
        db_session,
    ) -> QuotationAccessToken:
        access_token = QuotationAccessToken(
            id=uuid.uuid4(),
            quotation_id=quotation_id,
            token_hash=uuid.uuid4().hex + uuid.uuid4().hex,
            expires_at=__import__("datetime")
            .datetime.now(__import__("datetime").UTC)
            .replace(microsecond=0)
            + __import__("datetime").timedelta(days=7),
        )
        db_session.add(access_token)
        await db_session.flush()
        await db_session.commit()
        return access_token

    async def test_get_access_tokens_success(
        self,
        client: AsyncClient,
        inquiry,
        quotation_payload,
        db_session,
    ):
        quotation = await self._create_quotation(
            client,
            inquiry,
            quotation_payload,
        )

        token = await self._create_access_token(
            client,
            uuid.UUID(quotation["quotation_id"]),
            db_session,
        )

        response = await client.get(
            f"/api/v1/admin/quotations/{quotation['quotation_id']}/access-tokens"
        )

        assert response.status_code == 200
        body = response.json()

        assert body["quotation_id"] == quotation["quotation_id"]
        assert body["total_items"] == 1
        assert len(body["items"]) == 1

        item = body["items"][0]
        assert item["token_id"] == str(token.id)
        assert item["expires_at"] is not None
        assert item["last_accessed_at"] is None
        assert item["revoked_at"] is None
        assert item["created_at"] is not None
        assert "token_hash" not in item

    async def test_get_access_tokens_empty(
        self,
        client: AsyncClient,
        inquiry,
        quotation_payload,
    ):
        quotation = await self._create_quotation(
            client,
            inquiry,
            quotation_payload,
        )

        response = await client.get(
            f"/api/v1/admin/quotations/{quotation['quotation_id']}/access-tokens"
        )

        assert response.status_code == 200
        body = response.json()

        assert body["quotation_id"] == quotation["quotation_id"]
        assert body["items"] == []
        assert body["total_items"] == 0

    async def test_get_access_tokens_quotation_not_found(
        self,
        client: AsyncClient,
    ):
        response = await client.get(
            f"/api/v1/admin/quotations/{uuid.uuid4()}/access-tokens"
        )

        assert response.status_code == 404

    async def test_get_access_tokens_deleted_quotation_not_found(
        self,
        client: AsyncClient,
        inquiry,
        quotation_payload,
    ):
        quotation = await self._create_quotation(
            client,
            inquiry,
            quotation_payload,
        )

        delete_response = await client.delete(
            f"/api/v1/admin/quotations/{quotation['quotation_id']}"
        )
        assert delete_response.status_code == 204

        response = await client.get(
            f"/api/v1/admin/quotations/{quotation['quotation_id']}/access-tokens"
        )

        assert response.status_code == 404

    async def test_get_access_tokens_requires_authentication(
        self,
        anonymous_client: AsyncClient,
    ):
        response = await anonymous_client.get(
            f"/api/v1/admin/quotations/{uuid.uuid4()}/access-tokens"
        )

        assert response.status_code == 401
