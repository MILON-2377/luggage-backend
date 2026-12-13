import hashlib
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.quotation.enums.quotation_status import QuotationStatus
from app.modules.quotation.models.quotation import Quotation
from app.modules.quotation.models.quotation_acceptance import QuotationAcceptance
from app.modules.quotation.models.quotation_access_token import QuotationAccessToken

from .conftest import ADMIN_QUOTATIONS_URL, PUBLIC_QUOTATIONS_URL

pytestmark = pytest.mark.asyncio


class TestAcceptPublicQuotation:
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

    async def _get_access_token(
        self,
        db_session: AsyncSession,
        token: str,
    ) -> QuotationAccessToken:
        token_hash = hashlib.sha256(token.encode()).hexdigest()

        result = await db_session.execute(
            select(QuotationAccessToken).where(
                QuotationAccessToken.token_hash == token_hash,
            )
        )
        access_token = result.scalar_one()
        return access_token

    async def test_accept_public_quotation_success(
        self,
        admin_client: AsyncClient,
        public_client: AsyncClient,
        inquiry,
        quotation_payload,
        quotation_version_payload: dict,
        db_session: AsyncSession,
    ) -> None:
        quotation_id, token = await self._create_public_quotation(
            admin_client,
            inquiry,
            quotation_payload,
            quotation_version_payload,
        )

        response = await public_client.post(
            f"{PUBLIC_QUOTATIONS_URL}/{token}/accept",
            json={
                "accepted_by_name": "  John Smith  ",
                "accepted_by_email": "  JOHN@EXAMPLE.COM  ",
            },
        )

        assert response.status_code == 200

        body = response.json()
        assert body["quotation_id"] == str(quotation_id)
        assert body["status"] == "accepted"
        assert body["quotation_number"]
        assert body["accepted_at"]

        result = await db_session.execute(
            select(Quotation).where(Quotation.id == quotation_id)
        )
        quotation = result.scalar_one()

        assert quotation.status == QuotationStatus.ACCEPTED

        acceptance_result = await db_session.execute(
            select(QuotationAcceptance).where(
                QuotationAcceptance.quotation_id == quotation_id,
            )
        )
        acceptance = acceptance_result.scalar_one()

        assert acceptance.quotation_version_id == quotation.current_version_id
        assert acceptance.accepted_by_name == "John Smith"
        assert acceptance.accepted_by_email == "john@example.com"
        assert acceptance.acceptance_method.value == "web_link"
        assert acceptance.ip_address is not None
        assert acceptance.accepted_at is not None

    async def test_accept_public_quotation_requires_no_authentication(
        self,
        admin_client: AsyncClient,
        public_client: AsyncClient,
        inquiry,
        quotation_payload,
        quotation_version_payload: dict,
    ) -> None:
        _, token = await self._create_public_quotation(
            admin_client,
            inquiry,
            quotation_payload,
            quotation_version_payload,
        )

        response = await public_client.post(
            f"{PUBLIC_QUOTATIONS_URL}/{token}/accept",
            json={
                "accepted_by_name": "John Smith",
                "accepted_by_email": "john@example.com",
            },
        )

        assert response.status_code == 200
        assert response.json()["status"] == "accepted"

    async def test_accept_public_quotation_invalid_token(
        self,
        public_client: AsyncClient,
    ) -> None:
        response = await public_client.post(
            f"{PUBLIC_QUOTATIONS_URL}/invalid-token/accept",
            json={
                "accepted_by_name": "John Smith",
                "accepted_by_email": "john@example.com",
            },
        )

        assert response.status_code == 404

    async def test_accept_public_quotation_revoked_token(
        self,
        admin_client: AsyncClient,
        public_client: AsyncClient,
        inquiry,
        quotation_payload,
        quotation_version_payload: dict,
        db_session: AsyncSession,
    ) -> None:
        _, token = await self._create_public_quotation(
            admin_client,
            inquiry,
            quotation_payload,
            quotation_version_payload,
        )

        access_token = await self._get_access_token(db_session, token)
        access_token.revoked_at = datetime.now(UTC)
        await db_session.commit()

        response = await public_client.post(
            f"{PUBLIC_QUOTATIONS_URL}/{token}/accept",
            json={
                "accepted_by_name": "John Smith",
                "accepted_by_email": "john@example.com",
            },
        )

        assert response.status_code == 404

    async def test_accept_public_quotation_expired_access_token(
        self,
        admin_client: AsyncClient,
        public_client: AsyncClient,
        inquiry,
        quotation_payload,
        quotation_version_payload: dict,
        db_session: AsyncSession,
    ) -> None:
        _, token = await self._create_public_quotation(
            admin_client,
            inquiry,
            quotation_payload,
            quotation_version_payload,
        )

        access_token = await self._get_access_token(db_session, token)
        now = datetime.now(UTC)

        access_token.created_at = now - timedelta(days=2)
        access_token.expires_at = now - timedelta(days=1)

        await db_session.commit()

        response = await public_client.post(
            f"{PUBLIC_QUOTATIONS_URL}/{token}/accept",
            json={
                "accepted_by_name": "John Smith",
                "accepted_by_email": "john@example.com",
            },
        )

        assert response.status_code == 404

    async def test_accept_public_quotation_already_accepted(
        self,
        admin_client: AsyncClient,
        public_client: AsyncClient,
        inquiry,
        quotation_payload,
        quotation_version_payload: dict,
    ) -> None:
        _, token = await self._create_public_quotation(
            admin_client,
            inquiry,
            quotation_payload,
            quotation_version_payload,
        )

        payload = {
            "accepted_by_name": "John Smith",
            "accepted_by_email": "john@example.com",
        }

        first_response = await public_client.post(
            f"{PUBLIC_QUOTATIONS_URL}/{token}/accept",
            json=payload,
        )
        assert first_response.status_code == 200

        second_response = await public_client.post(
            f"{PUBLIC_QUOTATIONS_URL}/{token}/accept",
            json=payload,
        )

        assert second_response.status_code == 409

    async def test_accept_public_quotation_invalid_status(
        self,
        admin_client: AsyncClient,
        public_client: AsyncClient,
        inquiry,
        quotation_payload,
        quotation_version_payload: dict,
        db_session: AsyncSession,
    ) -> None:
        quotation_id, token = await self._create_public_quotation(
            admin_client,
            inquiry,
            quotation_payload,
            quotation_version_payload,
        )

        await db_session.execute(
            update(Quotation)
            .where(Quotation.id == quotation_id)
            .values(status=QuotationStatus.DRAFT)
        )
        await db_session.commit()

        response = await public_client.post(
            f"{PUBLIC_QUOTATIONS_URL}/{token}/accept",
            json={
                "accepted_by_name": "John Smith",
                "accepted_by_email": "john@example.com",
            },
        )

        assert response.status_code == 409

    async def test_accept_public_quotation_expired_validity(
        self,
        admin_client: AsyncClient,
        public_client: AsyncClient,
        inquiry,
        quotation_payload,
        quotation_version_payload: dict,
        db_session: AsyncSession,
    ) -> None:
        quotation_id, token = await self._create_public_quotation(
            admin_client,
            inquiry,
            quotation_payload,
            quotation_version_payload,
        )

        now = datetime.now(UTC)

        await db_session.execute(
            update(Quotation)
            .where(Quotation.id == quotation_id)
            .values(
                created_at=now - timedelta(days=2),
                valid_until=now - timedelta(days=1),
            )
        )
        await db_session.commit()

        response = await public_client.post(
            f"{PUBLIC_QUOTATIONS_URL}/{token}/accept",
            json={
                "accepted_by_name": "John Smith",
                "accepted_by_email": "john@example.com",
            },
        )

        assert response.status_code == 409


    async def test_accept_public_quotation_rejects_empty_name(
        self,
        admin_client: AsyncClient,
        public_client: AsyncClient,
        inquiry,
        quotation_payload,
        quotation_version_payload: dict,
    ) -> None:
        _, token = await self._create_public_quotation(
            admin_client,
            inquiry,
            quotation_payload,
            quotation_version_payload,
        )

        response = await public_client.post(
            f"{PUBLIC_QUOTATIONS_URL}/{token}/accept",
            json={
                "accepted_by_name": "   ",
                "accepted_by_email": "john@example.com",
            },
        )

        assert response.status_code == 422

    async def test_accept_public_quotation_rejects_invalid_email(
        self,
        admin_client: AsyncClient,
        public_client: AsyncClient,
        inquiry,
        quotation_payload,
        quotation_version_payload: dict,
    ) -> None:
        _, token = await self._create_public_quotation(
            admin_client,
            inquiry,
            quotation_payload,
            quotation_version_payload,
        )

        response = await public_client.post(
            f"{PUBLIC_QUOTATIONS_URL}/{token}/accept",
            json={
                "accepted_by_name": "John Smith",
                "accepted_by_email": "invalid-email",
            },
        )

        assert response.status_code == 422

    async def test_accept_public_quotation_requires_name_and_email(
        self,
        admin_client: AsyncClient,
        public_client: AsyncClient,
        inquiry,
        quotation_payload,
        quotation_version_payload: dict,
    ) -> None:
        _, token = await self._create_public_quotation(
            admin_client,
            inquiry,
            quotation_payload,
            quotation_version_payload,
        )

        response = await public_client.post(
            f"{PUBLIC_QUOTATIONS_URL}/{token}/accept",
            json={},
        )

        assert response.status_code == 422

    async def test_accept_public_quotation_stores_user_agent_and_metadata(
        self,
        admin_client: AsyncClient,
        public_client: AsyncClient,
        inquiry,
        quotation_payload,
        quotation_version_payload: dict,
        db_session: AsyncSession,
    ) -> None:
        quotation_id, token = await self._create_public_quotation(
            admin_client,
            inquiry,
            quotation_payload,
            quotation_version_payload,
        )

        user_agent = "PublicQuotationAcceptanceTest/1.0"

        response = await public_client.post(
            f"{PUBLIC_QUOTATIONS_URL}/{token}/accept",
            json={
                "accepted_by_name": "John Smith",
                "accepted_by_email": "john@example.com",
            },
            headers={"user-agent": user_agent},
        )

        assert response.status_code == 200

        result = await db_session.execute(
            select(QuotationAcceptance).where(
                QuotationAcceptance.quotation_id == quotation_id,
            )
        )
        acceptance = result.scalar_one()

        assert acceptance.accepted_by_name == "John Smith"
        assert acceptance.accepted_by_email == "john@example.com"
        assert acceptance.acceptance_method.value == "web_link"
        assert acceptance.user_agent == user_agent
        assert acceptance.ip_address is not None
        assert acceptance.accepted_at is not None

    async def test_accept_public_quotation_updates_access_token_last_accessed_at(
        self,
        admin_client: AsyncClient,
        public_client: AsyncClient,
        inquiry,
        quotation_payload,
        quotation_version_payload: dict,
        db_session: AsyncSession,
    ) -> None:
        _, token = await self._create_public_quotation(
            admin_client,
            inquiry,
            quotation_payload,
            quotation_version_payload,
        )

        access_token = await self._get_access_token(db_session, token)

        assert access_token.last_accessed_at is None

        response = await public_client.post(
            f"{PUBLIC_QUOTATIONS_URL}/{token}/accept",
            json={
                "accepted_by_name": "John Smith",
                "accepted_by_email": "john@example.com",
            },
        )

        assert response.status_code == 200

        await db_session.refresh(access_token)

        assert access_token.last_accessed_at is not None
        assert access_token.last_accessed_at <= datetime.now(UTC)