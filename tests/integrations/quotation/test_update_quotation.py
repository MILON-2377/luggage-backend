import uuid
from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.quotation.enums import QuotationStatus
from app.modules.quotation.models.quotation import Quotation
from app.modules.quotation.models.quotation_version import QuotationVersion

from .conftest import QUOTATIONS_URL

pytestmark = pytest.mark.asyncio


def _url(quotation_id: uuid.UUID | str) -> str:
    return f"{QUOTATIONS_URL}/{quotation_id}"


def _error_code(response) -> str:
    return response.json()["error"]["code"]


async def _create_quotation(
    db_session: AsyncSession,
    inquiry_id: uuid.UUID,
    valid_until: datetime,
) -> Quotation:
    quotation = Quotation(
        id=uuid.uuid4(),
        inquiry_id=inquiry_id,
        quotation_number=f"QT-TEST-{uuid.uuid4().hex[:12].upper()}",
        status=QuotationStatus.DRAFT,
        valid_until=valid_until,
    )
    db_session.add(quotation)
    await db_session.flush()
    return quotation


class TestUpdateQuotationSuccess:
    async def test_updates_valid_until(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        inquiry,
    ):
        original_valid_until = datetime.now(UTC) + timedelta(days=10)
        quotation = await _create_quotation(
            db_session,
            inquiry.id,
            original_valid_until,
        )
        await db_session.commit()

        new_valid_until = datetime.now(UTC) + timedelta(days=30)

        response = await client.patch(
            _url(quotation.id),
            json={"valid_until": new_valid_until.isoformat()},
        )

        assert response.status_code == 200

        data = response.json()
        assert data["quotation_id"] == str(quotation.id)
        assert datetime.fromisoformat(data["valid_until"]) == new_valid_until

        await db_session.refresh(quotation)
        assert quotation.valid_until == new_valid_until

    async def test_preserves_quotation_metadata(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        inquiry,
    ):
        quotation = await _create_quotation(
            db_session,
            inquiry.id,
            datetime.now(UTC) + timedelta(days=10),
        )
        original_number = quotation.quotation_number
        await db_session.commit()

        response = await client.patch(
            _url(quotation.id),
            json={
                "valid_until": (datetime.now(UTC) + timedelta(days=30)).isoformat(),
            },
        )

        assert response.status_code == 200

        await db_session.refresh(quotation)
        assert quotation.quotation_number == original_number
        assert quotation.status == QuotationStatus.DRAFT
        assert quotation.inquiry_id == inquiry.id


class TestUpdateQuotationNotFound:
    async def test_returns_not_found(
        self,
        client: AsyncClient,
    ):
        response = await client.patch(
            _url(uuid.uuid4()),
            json={
                "valid_until": (datetime.now(UTC) + timedelta(days=30)).isoformat(),
            },
        )

        assert response.status_code == 404
        assert _error_code(response) == "QUOTATION_NOT_FOUND"


class TestUpdateQuotationValidation:
    async def test_rejects_past_valid_until(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        inquiry,
    ):
        quotation = await _create_quotation(
            db_session,
            inquiry.id,
            datetime.now(UTC) + timedelta(days=10),
        )
        await db_session.commit()

        response = await client.patch(
            _url(quotation.id),
            json={
                "valid_until": (datetime.now(UTC) - timedelta(days=1)).isoformat(),
            },
        )

        assert response.status_code == 422
        assert _error_code(response) == "QUOTATION_INVALID_VALID_UNTIL"

    async def test_rejects_missing_valid_until(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        inquiry,
    ):
        quotation = await _create_quotation(
            db_session,
            inquiry.id,
            datetime.now(UTC) + timedelta(days=10),
        )
        await db_session.commit()

        response = await client.patch(
            _url(quotation.id),
            json={},
        )

        assert response.status_code == 422

    async def test_rejects_unknown_fields(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        inquiry,
    ):
        quotation = await _create_quotation(
            db_session,
            inquiry.id,
            datetime.now(UTC) + timedelta(days=10),
        )
        await db_session.commit()

        response = await client.patch(
            _url(quotation.id),
            json={
                "valid_until": (datetime.now(UTC) + timedelta(days=30)).isoformat(),
                "status": "accepted",
            },
        )

        assert response.status_code == 422


class TestUpdateQuotationStatus:
    @pytest.mark.parametrize(
        "quotation_status",
        [
            QuotationStatus.SENT,
            QuotationStatus.ACCEPTED,
            QuotationStatus.REJECTED,
            QuotationStatus.EXPIRED,
            QuotationStatus.CANCELLED,
        ],
    )
    async def test_rejects_non_draft_quotation(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        inquiry,
        quotation_status: QuotationStatus,
    ):
        quotation = await _create_quotation(
            db_session,
            inquiry.id,
            datetime.now(UTC) + timedelta(days=10),
        )

        version = QuotationVersion(
            id=uuid.uuid4(),
            quotation_id=quotation.id,
            version_number=1,
            subtotal=100,
            discount_amount=0,
            shipping_cost=0,
            tax_amount=0,
            total_amount=100,
            currency="USD",
        )
        db_session.add(version)
        await db_session.flush()

        quotation.current_version_id = version.id
        quotation.status = quotation_status
        await db_session.commit()

        response = await client.patch(
            _url(quotation.id),
            json={
                "valid_until": (datetime.now(UTC) + timedelta(days=30)).isoformat(),
            },
        )

        assert response.status_code == 409
        assert _error_code(response) == "QUOTATION_INVALID_STATUS"


class TestUpdateQuotationAuthentication:
    async def test_requires_authentication(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
        inquiry,
    ):
        quotation = await _create_quotation(
            db_session,
            inquiry.id,
            datetime.now(UTC) + timedelta(days=10),
        )
        await db_session.commit()

        response = await anonymous_client.patch(
            _url(quotation.id),
            json={
                "valid_until": (datetime.now(UTC) + timedelta(days=30)).isoformat(),
            },
        )

        assert response.status_code == 401


class TestUpdateQuotationTimezone:
    async def test_preserves_timezone_instant(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        inquiry,
    ):
        quotation = await _create_quotation(
            db_session,
            inquiry.id,
            datetime.now(UTC) + timedelta(days=10),
        )
        await db_session.commit()

        new_valid_until = (datetime.now(UTC) + timedelta(days=30)).replace(
            microsecond=0
        )

        offset_valid_until = new_valid_until.astimezone(
            __import__("datetime").timezone(timedelta(hours=9))
        )

        response = await client.patch(
            _url(quotation.id),
            json={"valid_until": offset_valid_until.isoformat()},
        )

        assert response.status_code == 200

        returned_date = datetime.fromisoformat(response.json()["valid_until"])

        assert returned_date == new_valid_until

        await db_session.refresh(quotation)
        assert quotation.valid_until == new_valid_until


class TestUpdateQuotationBoundary:
    async def test_rejects_valid_until_in_the_past(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        inquiry,
    ):
        quotation = await _create_quotation(
            db_session,
            inquiry.id,
            datetime.now(UTC) + timedelta(days=10),
        )
        await db_session.commit()

        response = await client.patch(
            _url(quotation.id),
            json={
                "valid_until": (datetime.now(UTC) - timedelta(seconds=1)).isoformat(),
            },
        )

        assert response.status_code == 422
        assert _error_code(response) == "QUOTATION_INVALID_VALID_UNTIL"


class TestUpdateQuotationDeleted:
    async def test_cannot_update_soft_deleted_quotation(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        inquiry,
    ):
        quotation = await _create_quotation(
            db_session,
            inquiry.id,
            datetime.now(UTC) + timedelta(days=10),
        )

        quotation.deleted_at = datetime.now(UTC)
        await db_session.commit()

        response = await client.patch(
            _url(quotation.id),
            json={
                "valid_until": (datetime.now(UTC) + timedelta(days=30)).isoformat(),
            },
        )

        assert response.status_code == 404
        assert _error_code(response) == "QUOTATION_NOT_FOUND"


class TestUpdateQuotationRollback:
    async def test_invalid_update_does_not_persist_changes(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        inquiry,
    ):
        original_valid_until = datetime.now(UTC) + timedelta(days=10)

        quotation = await _create_quotation(
            db_session,
            inquiry.id,
            original_valid_until,
        )
        await db_session.commit()

        response = await client.patch(
            _url(quotation.id),
            json={
                "valid_until": (datetime.now(UTC) - timedelta(days=1)).isoformat(),
            },
        )

        assert response.status_code == 422

        await db_session.refresh(quotation)
        assert quotation.valid_until == original_valid_until
