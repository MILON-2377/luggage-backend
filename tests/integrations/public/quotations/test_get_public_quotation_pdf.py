import hashlib
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.security.sha256_token_hasher import SHA256TokenHasher
from app.modules.quotation.models.quotation_access_token import (
    QuotationAccessToken,
)

from .conftest import ADMIN_QUOTATIONS_URL, PUBLIC_QUOTATIONS_URL

pytestmark = pytest.mark.asyncio


class TestGetPublicQuotationPDF:
    async def _create_public_quotation(
        self,
        admin_client: AsyncClient,
        inquiry,
        quotation_payload,
        quotation_version_payload: dict,
    ) -> tuple[uuid.UUID, str]:
        response = await admin_client.post(
            ADMIN_QUOTATIONS_URL,
            json=quotation_payload(),
        )
        assert response.status_code == 201

        quotation_id = uuid.UUID(response.json()["quotation_id"])

        version_response = await admin_client.post(
            f"{ADMIN_QUOTATIONS_URL}/{quotation_id}/versions",
            json=quotation_version_payload,
        )
        assert version_response.status_code == 201

        send_response = await admin_client.post(
            f"{ADMIN_QUOTATIONS_URL}/{quotation_id}/send",
        )
        assert send_response.status_code == 200

        token_response = await admin_client.post(
            f"{ADMIN_QUOTATIONS_URL}/{quotation_id}/access-tokens",
        )
        assert token_response.status_code == 201

        return quotation_id, token_response.json()["access_token"]

    async def test_get_public_quotation_pdf_success(
        self,
        admin_client: AsyncClient,
        public_client: AsyncClient,
        inquiry,
        quotation_payload,
        quotation_version_payload,
        db_session: AsyncSession,
    ):
        quotation_id, token = await self._create_public_quotation(
            admin_client,
            inquiry,
            quotation_payload,
            quotation_version_payload,
        )

        response = await public_client.get(
            f"{PUBLIC_QUOTATIONS_URL}/{token}/pdf",
        )

        assert response.status_code == 200
        assert response.content.startswith(b"%PDF")
        assert response.headers["content-type"] == "application/pdf"
        assert response.headers["cache-control"] == "no-store"
        assert "attachment" in response.headers["content-disposition"]
        assert "quotation.pdf" in response.headers["content-disposition"]

        token_hash = hashlib.sha256(token.encode()).hexdigest()

        result = await db_session.execute(
            select(QuotationAccessToken).where(
                QuotationAccessToken.quotation_id == quotation_id,
                QuotationAccessToken.token_hash == token_hash,
            )
        )
        access_token = result.scalar_one()

        assert access_token.last_accessed_at is not None

    async def test_get_public_quotation_pdf_invalid_token(
        self,
        public_client: AsyncClient,
    ):
        response = await public_client.get(
            f"{PUBLIC_QUOTATIONS_URL}/invalid-token/pdf",
        )

        assert response.status_code == 404

    async def test_get_public_quotation_pdf_requires_no_authentication(
        self,
        admin_client: AsyncClient,
        public_client: AsyncClient,
        inquiry,
        quotation_payload,
        quotation_version_payload,
    ):
        _, token = await self._create_public_quotation(
            admin_client,
            inquiry,
            quotation_payload,
            quotation_version_payload,
        )

        response = await public_client.get(
            f"{PUBLIC_QUOTATIONS_URL}/{token}/pdf",
        )

        assert response.status_code == 200
        assert response.content.startswith(b"%PDF")

    async def test_get_public_quotation_pdf_revoked_token(
        self,
        admin_client: AsyncClient,
        public_client: AsyncClient,
        inquiry,
        quotation_payload,
        quotation_version_payload,
        db_session: AsyncSession,
    ):
        quotation_id, token = await self._create_public_quotation(
            admin_client,
            inquiry,
            quotation_payload,
            quotation_version_payload,
        )

        token_hash = SHA256TokenHasher().hash_token(token)

        result = await db_session.execute(
            select(QuotationAccessToken).where(
                QuotationAccessToken.quotation_id == quotation_id,
                QuotationAccessToken.token_hash == token_hash,
            )
        )
        access_token = result.scalar_one()
        access_token.revoked_at = datetime.now(UTC)
        await db_session.commit()

        response = await public_client.get(
            f"{PUBLIC_QUOTATIONS_URL}/{token}/pdf",
        )

        assert response.status_code == 404

    async def test_get_public_quotation_pdf_expired_token(
        self,
        admin_client: AsyncClient,
        public_client: AsyncClient,
        inquiry,
        quotation_payload,
        quotation_version_payload,
        db_session: AsyncSession,
    ):
        quotation_id, token = await self._create_public_quotation(
            admin_client,
            inquiry,
            quotation_payload,
            quotation_version_payload,
        )

        token_hash = hashlib.sha256(token.encode()).hexdigest()

        result = await db_session.execute(
            select(QuotationAccessToken).where(
                QuotationAccessToken.quotation_id == quotation_id,
                QuotationAccessToken.token_hash == token_hash,
            )
        )
        access_token = result.scalar_one()
        access_token.expires_at = datetime.now(UTC) - timedelta(seconds=1)
        await db_session.commit()

        response = await public_client.get(
            f"{PUBLIC_QUOTATIONS_URL}/{token}/pdf",
        )

        assert response.status_code == 404

    async def test_get_public_quotation_pdf_deleted_quotation(
        self,
        admin_client: AsyncClient,
        public_client: AsyncClient,
        inquiry,
        quotation_payload,
        quotation_version_payload,
    ):
        quotation_id, token = await self._create_public_quotation(
            admin_client,
            inquiry,
            quotation_payload,
            quotation_version_payload,
        )

        delete_response = await admin_client.delete(
            f"{ADMIN_QUOTATIONS_URL}/{quotation_id}",
        )
        assert delete_response.status_code == 204

        response = await public_client.get(
            f"{PUBLIC_QUOTATIONS_URL}/{token}/pdf",
        )

        assert response.status_code == 404

    async def test_get_public_quotation_pdf_expired_token_does_not_update_access_time(
        self,
        admin_client: AsyncClient,
        public_client: AsyncClient,
        inquiry,
        quotation_payload,
        quotation_version_payload,
        db_session: AsyncSession,
    ):
        quotation_id, token = await self._create_public_quotation(
            admin_client,
            inquiry,
            quotation_payload,
            quotation_version_payload,
        )

        token_hash = hashlib.sha256(token.encode()).hexdigest()

        result = await db_session.execute(
            select(QuotationAccessToken).where(
                QuotationAccessToken.quotation_id == quotation_id,
                QuotationAccessToken.token_hash == token_hash,
            )
        )
        access_token = result.scalar_one()

        previous_access = datetime.now(UTC) - timedelta(minutes=5)
        access_token.last_accessed_at = previous_access
        access_token.expires_at = datetime.now(UTC) - timedelta(seconds=1)
        await db_session.commit()

        response = await public_client.get(
            f"{PUBLIC_QUOTATIONS_URL}/{token}/pdf",
        )

        assert response.status_code == 404

        await db_session.refresh(access_token)

        assert access_token.last_accessed_at == previous_access

    async def test_get_public_quotation_pdf_response_is_not_cached(
        self,
        admin_client: AsyncClient,
        public_client: AsyncClient,
        inquiry,
        quotation_payload,
        quotation_version_payload,
    ):
        _, token = await self._create_public_quotation(
            admin_client,
            inquiry,
            quotation_payload,
            quotation_version_payload,
        )

        response = await public_client.get(
            f"{PUBLIC_QUOTATIONS_URL}/{token}/pdf",
        )

        assert response.status_code == 200
        assert response.headers["cache-control"] == "no-store"