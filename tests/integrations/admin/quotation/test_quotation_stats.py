import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.quotation.enums import QuotationStatus
from app.modules.quotation.models.quotation import Quotation
from app.modules.quotation.models.quotation_version import QuotationVersion

from .conftest import QUOTATIONS_URL

pytestmark = pytest.mark.asyncio


STATS_URL = f"{QUOTATIONS_URL}/stats"


async def _create_quotation(
    db_session: AsyncSession,
    inquiry_id: uuid.UUID,
    status: QuotationStatus,
    valid_until: datetime | None = None,
) -> Quotation:
    quotation = Quotation(
        id=uuid.uuid4(),
        inquiry_id=inquiry_id,
        quotation_number=f"QT-TEST-{uuid.uuid4().hex[:12].upper()}",
        status=QuotationStatus.DRAFT,
        valid_until=valid_until or datetime.now(UTC) + timedelta(days=30),
    )
    db_session.add(quotation)
    await db_session.flush()

    if status != QuotationStatus.DRAFT:
        version = QuotationVersion(
            id=uuid.uuid4(),
            quotation_id=quotation.id,
            version_number=1,
            subtotal=Decimal("100.00"),
            discount_amount=Decimal("0.00"),
            shipping_cost=Decimal("0.00"),
            tax_amount=Decimal("0.00"),
            total_amount=Decimal("100.00"),
            currency="USD",
        )
        db_session.add(version)
        await db_session.flush()

        quotation.current_version_id = version.id
        quotation.status = status
        await db_session.flush()

    return quotation


class TestQuotationStatsResponse:
    async def test_returns_all_statistics_fields(
        self,
        client: AsyncClient,
    ) -> None:
        response = await client.get(STATS_URL)

        assert response.status_code == 200

        data = response.json()
        assert set(data) == {
            "total_quotations",
            "draft_count",
            "sent_count",
            "accepted_count",
            "rejected_count",
            "expired_count",
            "cancelled_count",
            "expiring_within_7_days",
        }

    async def test_returns_zero_counts_when_no_quotations_exist(
        self,
        client: AsyncClient,
    ) -> None:
        response = await client.get(STATS_URL)

        assert response.status_code == 200

        data = response.json()
        assert data == {
            "total_quotations": 0,
            "draft_count": 0,
            "sent_count": 0,
            "accepted_count": 0,
            "rejected_count": 0,
            "expired_count": 0,
            "cancelled_count": 0,
            "expiring_within_7_days": 0,
        }


class TestQuotationStatsStatusCounts:
    async def test_counts_quotations_by_status(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        inquiry,
    ) -> None:
        statuses = [
            QuotationStatus.DRAFT,
            QuotationStatus.DRAFT,
            QuotationStatus.SENT,
            QuotationStatus.SENT,
            QuotationStatus.SENT,
            QuotationStatus.ACCEPTED,
            QuotationStatus.REJECTED,
            QuotationStatus.EXPIRED,
            QuotationStatus.CANCELLED,
        ]

        for status in statuses:
            await _create_quotation(
                db_session=db_session,
                inquiry_id=inquiry.id,
                status=status,
            )

        await db_session.commit()

        response = await client.get(STATS_URL)

        assert response.status_code == 200

        data = response.json()
        assert data["total_quotations"] == 9
        assert data["draft_count"] == 2
        assert data["sent_count"] == 3
        assert data["accepted_count"] == 1
        assert data["rejected_count"] == 1
        assert data["expired_count"] == 1
        assert data["cancelled_count"] == 1

    async def test_excludes_soft_deleted_quotations(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        inquiry,
    ) -> None:
        quotation = await _create_quotation(
            db_session=db_session,
            inquiry_id=inquiry.id,
            status=QuotationStatus.DRAFT,
        )
        quotation.deleted_at = datetime.now(UTC)

        await db_session.commit()

        response = await client.get(STATS_URL)

        assert response.status_code == 200
        assert response.json()["total_quotations"] == 0


class TestQuotationStatsExpiring:
    async def test_counts_sent_quotations_expiring_within_seven_days(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        inquiry,
    ) -> None:
        now = datetime.now(UTC)

        await _create_quotation(
            db_session,
            inquiry.id,
            QuotationStatus.SENT,
            now + timedelta(days=3),
        )
        await _create_quotation(
            db_session,
            inquiry.id,
            QuotationStatus.SENT,
            now + timedelta(days=7),
        )

        await db_session.commit()

        response = await client.get(STATS_URL)

        assert response.status_code == 200
        assert response.json()["expiring_within_7_days"] == 2

    async def test_excludes_quotations_outside_expiration_window(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        inquiry,
    ) -> None:
        now = datetime.now(UTC)

        # SENT: expires after the 7-day window.
        await _create_quotation(
            db_session,
            inquiry.id,
            QuotationStatus.SENT,
            now + timedelta(days=8),
        )

        # DRAFT: expires within 7 days, but is not SENT.
        await _create_quotation(
            db_session,
            inquiry.id,
            QuotationStatus.DRAFT,
            now + timedelta(days=3),
        )

        # ACCEPTED: expires within 7 days, but is not SENT.
        await _create_quotation(
            db_session,
            inquiry.id,
            QuotationStatus.ACCEPTED,
            now + timedelta(days=3),
        )

        await db_session.commit()

        response = await client.get(STATS_URL)

        assert response.status_code == 200
        assert response.json()["expiring_within_7_days"] == 0

    async def test_excludes_soft_deleted_expiring_quotations(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        inquiry,
    ) -> None:
        quotation = await _create_quotation(
            db_session,
            inquiry.id,
            QuotationStatus.SENT,
            datetime.now(UTC) + timedelta(days=3),
        )
        quotation.deleted_at = datetime.now(UTC)

        await db_session.commit()

        response = await client.get(STATS_URL)

        assert response.status_code == 200
        assert response.json()["expiring_within_7_days"] == 0


class TestQuotationStatsAuthentication:
    async def test_requires_admin_authentication(
        self,
        anonymous_client: AsyncClient,
    ) -> None:
        response = await anonymous_client.get(STATS_URL)

        assert response.status_code in (401, 403)
