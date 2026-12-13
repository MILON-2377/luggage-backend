import hashlib
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.quotation.enums.change_request_status import (
    ChangeRequestStatus,
)
from app.modules.quotation.enums.quotation_status import QuotationStatus
from app.modules.quotation.models.quotation import Quotation
from app.modules.quotation.models.quotation_access_token import (
    QuotationAccessToken,
)
from app.modules.quotation.models.quotation_change_request import (
    QuotationChangeRequest,
)

from .conftest import ADMIN_QUOTATIONS_URL, PUBLIC_QUOTATIONS_URL

pytestmark = pytest.mark.asyncio


class TestCreatePublicQuotationChangeRequest:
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
        return result.scalar_one()

    @staticmethod
    def _payload(**overrides) -> dict:
        payload = {
            "requested_by_name": "John Smith",
            "requested_by_email": "john@example.com",
            "message": "Please revise the quoted unit price.",
        }
        payload.update(overrides)
        return payload

    async def test_create_public_quotation_change_request_success(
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
            f"{PUBLIC_QUOTATIONS_URL}/{token}/change-requests",
            json=self._payload(
                requested_by_name="  John Smith  ",
                requested_by_email="  JOHN@EXAMPLE.COM  ",
                message="  Please revise the quoted unit price.  ",
            ),
        )

        assert response.status_code == 201

        body = response.json()
        assert body["change_request_id"]
        assert body["quotation_id"] == str(quotation_id)
        assert body["quotation_number"]
        assert body["quotation_version_id"]
        assert body["requested_by_name"] == "John Smith"
        assert body["requested_by_email"] == "john@example.com"
        assert body["message"] == "Please revise the quoted unit price."
        assert body["status"] == "open"
        assert body["created_at"]

        result = await db_session.execute(
            select(QuotationChangeRequest).where(
                QuotationChangeRequest.id == uuid.UUID(body["change_request_id"]),
            )
        )
        change_request = result.scalar_one()

        assert change_request.quotation_id == quotation_id
        assert change_request.quotation_version_id == uuid.UUID(
            body["quotation_version_id"]
        )
        assert change_request.status == ChangeRequestStatus.OPEN
        assert change_request.ip_address is not None
        assert change_request.created_at is not None

        quotation_result = await db_session.execute(
            select(Quotation).where(Quotation.id == quotation_id)
        )
        quotation = quotation_result.scalar_one()

        assert quotation.status == QuotationStatus.SENT

    async def test_create_public_quotation_change_request_requires_no_authentication(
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
            f"{PUBLIC_QUOTATIONS_URL}/{token}/change-requests",
            json=self._payload(),
        )

        assert response.status_code == 201

    async def test_create_public_quotation_change_request_invalid_token(
        self,
        public_client: AsyncClient,
    ) -> None:
        response = await public_client.post(
            f"{PUBLIC_QUOTATIONS_URL}/invalid-token/change-requests",
            json=self._payload(),
        )

        assert response.status_code == 404

    async def test_create_public_quotation_change_request_revoked_token(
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
            f"{PUBLIC_QUOTATIONS_URL}/{token}/change-requests",
            json=self._payload(),
        )

        assert response.status_code == 404

    async def test_create_public_quotation_change_request_expired_access_token(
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
            f"{PUBLIC_QUOTATIONS_URL}/{token}/change-requests",
            json=self._payload(),
        )

        assert response.status_code == 404

    async def test_create_public_quotation_change_request_invalid_quotation_status(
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
            f"{PUBLIC_QUOTATIONS_URL}/{token}/change-requests",
            json=self._payload(),
        )

        assert response.status_code == 409

    async def test_create_public_quotation_change_request_cannot_change_accepted_quotation(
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

        accept_response = await public_client.post(
            f"{PUBLIC_QUOTATIONS_URL}/{token}/accept",
            json={
                "accepted_by_name": "John Smith",
                "accepted_by_email": "john@example.com",
            },
        )
        assert accept_response.status_code == 200

        response = await public_client.post(
            f"{PUBLIC_QUOTATIONS_URL}/{token}/change-requests",
            json=self._payload(),
        )

        assert response.status_code == 409

    async def test_create_public_quotation_change_request_cannot_change_rejected_quotation(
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

        reject_response = await public_client.post(
            f"{PUBLIC_QUOTATIONS_URL}/{token}/reject",
            json={
                "rejected_by_name": "John Smith",
                "rejected_by_email": "john@example.com",
            },
        )
        assert reject_response.status_code == 200

        response = await public_client.post(
            f"{PUBLIC_QUOTATIONS_URL}/{token}/change-requests",
            json=self._payload(),
        )

        assert response.status_code == 409

    async def test_create_public_quotation_change_request_expired_quotation_validity(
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
            f"{PUBLIC_QUOTATIONS_URL}/{token}/change-requests",
            json=self._payload(),
        )

        assert response.status_code == 409

    async def test_create_public_quotation_change_request_requires_all_fields(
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
            f"{PUBLIC_QUOTATIONS_URL}/{token}/change-requests",
            json={},
        )

        assert response.status_code == 422

    async def test_create_public_quotation_change_request_rejects_empty_name(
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
            f"{PUBLIC_QUOTATIONS_URL}/{token}/change-requests",
            json=self._payload(requested_by_name="   "),
        )

        assert response.status_code == 422

    async def test_create_public_quotation_change_request_rejects_invalid_email(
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
            f"{PUBLIC_QUOTATIONS_URL}/{token}/change-requests",
            json=self._payload(requested_by_email="invalid-email"),
        )

        assert response.status_code == 422

    async def test_create_public_quotation_change_request_rejects_empty_message(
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
            f"{PUBLIC_QUOTATIONS_URL}/{token}/change-requests",
            json=self._payload(message="   "),
        )

        assert response.status_code == 422

    async def test_create_public_quotation_change_request_rejects_name_over_max_length(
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
            f"{PUBLIC_QUOTATIONS_URL}/{token}/change-requests",
            json=self._payload(requested_by_name="J" * 256),
        )

        assert response.status_code == 422

    async def test_create_public_quotation_change_request_rejects_message_over_max_length(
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
            f"{PUBLIC_QUOTATIONS_URL}/{token}/change-requests",
            json=self._payload(message="M" * 10001),
        )

        assert response.status_code == 422

    async def test_create_public_quotation_change_request_stores_user_agent_and_metadata(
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

        user_agent = "PublicQuotationChangeRequestTest/1.0"

        response = await public_client.post(
            f"{PUBLIC_QUOTATIONS_URL}/{token}/change-requests",
            json=self._payload(),
            headers={"user-agent": user_agent},
        )

        assert response.status_code == 201

        result = await db_session.execute(
            select(QuotationChangeRequest).where(
                QuotationChangeRequest.quotation_id == quotation_id,
            )
        )
        change_request = result.scalar_one()

        assert change_request.user_agent == user_agent
        assert change_request.ip_address is not None
        assert change_request.created_at is not None

    async def test_create_public_quotation_change_request_updates_access_token_last_accessed_at(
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
            f"{PUBLIC_QUOTATIONS_URL}/{token}/change-requests",
            json=self._payload(),
        )

        assert response.status_code == 201

        await db_session.refresh(access_token)

        assert access_token.last_accessed_at is not None
        assert access_token.last_accessed_at <= datetime.now(UTC)

    async def test_create_public_quotation_change_request_allows_multiple_requests(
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

        first_response = await public_client.post(
            f"{PUBLIC_QUOTATIONS_URL}/{token}/change-requests",
            json=self._payload(message="Please revise the unit price."),
        )
        assert first_response.status_code == 201

        second_response = await public_client.post(
            f"{PUBLIC_QUOTATIONS_URL}/{token}/change-requests",
            json=self._payload(message="Please revise the delivery terms."),
        )
        assert second_response.status_code == 201

        result = await db_session.execute(
            select(QuotationChangeRequest).where(
                QuotationChangeRequest.quotation_id == quotation_id,
            )
        )

        assert len(result.scalars().all()) == 2
