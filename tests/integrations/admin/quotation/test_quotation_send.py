import uuid
from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.notification.models.email_outbox import EmailOutbox
from app.modules.quotation.enums import QuotationStatus
from app.modules.quotation.models.quotation import Quotation
from app.modules.quotation.models.quotation_access_token import (
    QuotationAccessToken,
)
from app.modules.quotation.models.quotation_activity import (
    QuotationActivity,
)

from .conftest import QUOTATIONS_URL

pytestmark = pytest.mark.asyncio


def _send_url(quotation_id: uuid.UUID | str) -> str:
    return f"{QUOTATIONS_URL}/{quotation_id}/send"


def _version_url(quotation_id: uuid.UUID | str) -> str:
    return f"{QUOTATIONS_URL}/{quotation_id}/versions"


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
    inquiry_id: uuid.UUID,
) -> uuid.UUID:
    response = await client.post(
        QUOTATIONS_URL,
        json={"inquiry_id": str(inquiry_id)},
    )
    assert response.status_code == 201
    return uuid.UUID(response.json()["quotation_id"])


async def _create_quotation_with_version(
    client: AsyncClient,
    inquiry_id: uuid.UUID,
) -> uuid.UUID:
    quotation_id = await _create_quotation(client, inquiry_id)

    response = await client.post(
        _version_url(quotation_id),
        json=_version_payload(),
    )
    assert response.status_code == 201

    return quotation_id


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


class TestSendQuotationSuccess:
    async def test_send_draft_quotation(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        inquiry,
    ):
        quotation_id = await _create_quotation_with_version(
            client,
            inquiry.id,
        )

        response = await client.post(_send_url(quotation_id))

        assert response.status_code == 200

        data = response.json()

        assert data["quotation_id"] == str(quotation_id)
        assert data["quotation_number"]
        assert data["recipient_email"] == inquiry.email
        assert data["status"] == QuotationStatus.SENT.value
        assert data["access_url"]
        assert data["expires_at"]

        quotation = await _get_quotation(db_session, quotation_id)

        assert quotation is not None
        assert quotation.status == QuotationStatus.SENT

        token_result = await db_session.execute(
            select(QuotationAccessToken).where(
                QuotationAccessToken.quotation_id == quotation_id,
                QuotationAccessToken.revoked_at.is_(None),
            ),
        )
        tokens = list(token_result.scalars().all())

        assert len(tokens) == 1
        assert tokens[0].token_hash
        assert tokens[0].token_hash not in data["access_url"]

        activity_result = await db_session.execute(
            select(QuotationActivity).where(
                QuotationActivity.quotation_id == quotation_id,
            ),
        )
        activities = list(activity_result.scalars().all())

        assert len(activities) >= 1


class TestSendQuotationBusinessRules:
    async def test_quotation_not_found(
        self,
        client: AsyncClient,
    ):
        response = await client.post(_send_url(uuid.uuid4()))

        assert response.status_code == 404
        assert _error_code(response) == "QUOTATION_NOT_FOUND"

    async def test_current_version_not_found(
        self,
        client: AsyncClient,
        inquiry,
    ):
        quotation_id = await _create_quotation(client, inquiry.id)

        response = await client.post(_send_url(quotation_id))

        assert response.status_code == 409
        assert _error_code(response) == "QUOTATION_CANNOT_BE_SENT"

    async def test_reject_cancelled_quotation(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        inquiry,
    ):
        quotation_id = await _create_quotation_with_version(
            client,
            inquiry.id,
        )

        quotation = await _get_quotation(db_session, quotation_id)
        assert quotation is not None

        quotation.status = QuotationStatus.CANCELLED
        await db_session.commit()

        response = await client.post(_send_url(quotation_id))

        assert response.status_code == 409
        assert _error_code(response) == "QUOTATION_CANNOT_BE_SENT"


class TestSendQuotationAuthentication:
    async def test_requires_authentication(
        self,
        anonymous_client: AsyncClient,
    ):
        response = await anonymous_client.post(
            _send_url(uuid.uuid4()),
        )

        assert response.status_code in (401, 403)


class TestSendQuotationResend:
    async def test_resend_revokes_previous_token_and_creates_new_token(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        inquiry,
    ):
        quotation_id = await _create_quotation_with_version(
            client,
            inquiry.id,
        )

        first_response = await client.post(_send_url(quotation_id))
        assert first_response.status_code == 200

        first_access_url = first_response.json()["access_url"]

        second_response = await client.post(_send_url(quotation_id))
        assert second_response.status_code == 200

        second_access_url = second_response.json()["access_url"]

        assert first_access_url != second_access_url

        tokens = list(
            (
                await db_session.scalars(
                    select(QuotationAccessToken).where(
                        QuotationAccessToken.quotation_id == quotation_id,
                    )
                )
            ).all()
        )

        assert len(tokens) == 2

        revoked_tokens = [token for token in tokens if token.revoked_at is not None]
        active_tokens = [token for token in tokens if token.revoked_at is None]

        assert len(revoked_tokens) == 1
        assert len(active_tokens) == 1

        quotation = await db_session.scalar(
            select(Quotation).where(Quotation.id == quotation_id)
        )

        assert quotation is not None
        assert quotation.status == QuotationStatus.SENT

        activities = list(
            (
                await db_session.scalars(
                    select(QuotationActivity).where(
                        QuotationActivity.quotation_id == quotation_id,
                    )
                )
            ).all()
        )

        actions = {activity.action.value for activity in activities}

        assert "sent" in actions
        assert "resent" in actions


class TestQuotationSendEmailOutbox:
    async def test_send_creates_pending_email_outbox(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        inquiry,
    ):
        quotation_id = await _create_quotation_with_version(
            client,
            inquiry.id,
        )

        response = await client.post(_send_url(quotation_id))

        assert response.status_code == 200

        outbox = await db_session.scalar(
            select(EmailOutbox).where(
                EmailOutbox.idempotency_key.like(f"quotation:{quotation_id}:send:%")
            )
        )

        assert outbox is not None
        assert outbox.status.value == "pending"
        assert outbox.payload_encrypted
        assert outbox.idempotency_key is not None
        assert outbox.attempt_count == 0
        assert outbox.sent_at is None
        assert outbox.failed_at is None

    async def test_resend_creates_separate_email_outbox_entry(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        inquiry,
    ):
        quotation_id = await _create_quotation_with_version(
            client,
            inquiry.id,
        )

        first_response = await client.post(_send_url(quotation_id))
        assert first_response.status_code == 200

        second_response = await client.post(_send_url(quotation_id))
        assert second_response.status_code == 200

        outboxes = list(
            (
                await db_session.scalars(
                    select(EmailOutbox).where(
                        EmailOutbox.idempotency_key.like(
                            f"quotation:{quotation_id}:send:%"
                        )
                    )
                )
            ).all()
        )

        assert len(outboxes) == 2

        idempotency_keys = {outbox.idempotency_key for outbox in outboxes}

        assert len(idempotency_keys) == 2


class TestQuotationSendToken:
    async def test_token_hash_is_stored_instead_of_raw_token(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        inquiry,
    ):
        quotation_id = await _create_quotation_with_version(
            client,
            inquiry.id,
        )

        response = await client.post(_send_url(quotation_id))

        assert response.status_code == 200

        access_url = response.json()["access_url"]

        from urllib.parse import parse_qs, urlparse

        raw_token = parse_qs(urlparse(access_url).query)["token"][0]

        token = await db_session.scalar(
            select(QuotationAccessToken).where(
                QuotationAccessToken.quotation_id == quotation_id,
                QuotationAccessToken.revoked_at.is_(None),
            )
        )

        assert token is not None
        assert token.token_hash != raw_token
        assert len(token.token_hash) == 64
        assert raw_token not in token.token_hash

    async def test_token_expiration_matches_send_response(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        inquiry,
    ):
        quotation_id = await _create_quotation_with_version(
            client,
            inquiry.id,
        )

        response = await client.post(_send_url(quotation_id))

        assert response.status_code == 200

        response_expiration = datetime.fromisoformat(
            response.json()["expires_at"].replace("Z", "+00:00")
        )

        token = await db_session.scalar(
            select(QuotationAccessToken).where(
                QuotationAccessToken.quotation_id == quotation_id,
                QuotationAccessToken.revoked_at.is_(None),
            )
        )

        assert token is not None
        assert token.expires_at == response_expiration
        assert token.expires_at > datetime.now(UTC)


class TestQuotationSendValidation:
    async def test_send_rejects_inquiry_without_email(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        inquiry,
    ):
        quotation_id = await _create_quotation_with_version(
            client,
            inquiry.id,
        )

        inquiry.email = None
        await db_session.commit()

        response = await client.post(_send_url(quotation_id))

        assert response.status_code == 409
        assert _error_code(response) == "QUOTATION_CANNOT_BE_SENT"

        quotation = await db_session.scalar(
            select(Quotation).where(Quotation.id == quotation_id)
        )

        assert quotation is not None
        assert quotation.status == QuotationStatus.DRAFT

        tokens = list(
            (
                await db_session.scalars(
                    select(QuotationAccessToken).where(
                        QuotationAccessToken.quotation_id == quotation_id,
                    )
                )
            ).all()
        )

        assert tokens == []

    async def test_send_rejects_expired_quotation(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        inquiry,
    ):
        quotation_id = await _create_quotation_with_version(
            client,
            inquiry.id,
        )

        quotation = await db_session.scalar(
            select(Quotation).where(Quotation.id == quotation_id)
        )

        assert quotation is not None

        now = datetime.now(UTC)

        quotation.created_at = now - timedelta(days=2)
        quotation.valid_until = now - timedelta(days=1)

        # Commit so the API's independent session sees the expired quotation.
        await db_session.commit()

        response = await client.post(_send_url(quotation_id))

        assert response.status_code == 422
        assert _error_code(response) == "QUOTATION_INVALID_VALID_UNTIL"

        tokens = list(
            (
                await db_session.scalars(
                    select(QuotationAccessToken).where(
                        QuotationAccessToken.quotation_id == quotation_id,
                    )
                )
            ).all()
        )

        assert tokens == []
