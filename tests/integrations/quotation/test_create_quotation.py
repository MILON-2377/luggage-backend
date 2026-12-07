import re
import uuid
from collections.abc import Callable
from datetime import UTC, datetime, timedelta, timezone
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.authentication.models import AdminUser
from app.modules.inquiry.models.inquiry import Inquiry
from app.modules.quotation.enums import QuotationStatus
from app.modules.quotation.models.quotation import Quotation

from .conftest import QUOTATIONS_URL

pytestmark = pytest.mark.asyncio

PayloadFactory = Callable[..., dict[str, Any]]

QUOTATION_NUMBER_PATTERN = re.compile(r"^QT-(\d{4})-(\d{6})$")


async def _count_for_inquiry(db_session: AsyncSession, inquiry_id: uuid.UUID) -> int:
    result = await db_session.execute(
        select(func.count())
        .select_from(Quotation)
        .where(Quotation.inquiry_id == inquiry_id)
    )
    return result.scalar_one()


async def _get_quotation(db_session: AsyncSession, quotation_id: str) -> Quotation:
    result = await db_session.execute(
        select(Quotation).where(Quotation.id == uuid.UUID(quotation_id))
    )
    return result.scalar_one()


def _error_code(response) -> str:
    return response.json()["error"]["code"]


class TestCreateQuotationSuccess:
    async def test_creates_draft_quotation(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        admin: AdminUser,
        inquiry: Inquiry,
        quotation_payload: PayloadFactory,
        valid_until: datetime,
    ) -> None:
        response = await client.post(
            QUOTATIONS_URL,
            json=quotation_payload(valid_until=valid_until.isoformat()),
        )

        assert response.status_code == 201
        body = response.json()
        assert set(body) == {
            "quotation_id",
            "inquiry_id",
            "quotation_number",
            "status",
            "valid_until",
        }
        assert body["inquiry_id"] == str(inquiry.id)
        assert body["status"] == "draft"
        assert datetime.fromisoformat(body["valid_until"]) == valid_until

        quotation = await _get_quotation(db_session, body["quotation_id"])
        assert quotation.inquiry_id == inquiry.id
        assert quotation.quotation_number == body["quotation_number"]
        assert quotation.status == QuotationStatus.DRAFT
        assert quotation.valid_until == valid_until
        assert quotation.current_version_id is None
        assert quotation.created_by == admin.id
        assert quotation.updated_by == admin.id
        assert quotation.deleted_at is None

    async def test_creates_quotation_without_valid_until(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        quotation_payload: PayloadFactory,
    ) -> None:
        response = await client.post(QUOTATIONS_URL, json=quotation_payload())

        assert response.status_code == 201
        body = response.json()
        assert body["valid_until"] is None

        quotation = await _get_quotation(db_session, body["quotation_id"])
        assert quotation.valid_until is None

    async def test_quotation_number_format(
        self,
        client: AsyncClient,
        quotation_payload: PayloadFactory,
    ) -> None:
        response = await client.post(QUOTATIONS_URL, json=quotation_payload())

        assert response.status_code == 201
        match = QUOTATION_NUMBER_PATTERN.match(response.json()["quotation_number"])
        assert match is not None
        assert int(match.group(1)) == datetime.now(UTC).year

    async def test_numbers_are_sequential_and_unique(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        inquiry: Inquiry,
        quotation_payload: PayloadFactory,
    ) -> None:
        first = await client.post(QUOTATIONS_URL, json=quotation_payload())
        second = await client.post(QUOTATIONS_URL, json=quotation_payload())

        assert first.status_code == 201
        assert second.status_code == 201

        first_match = QUOTATION_NUMBER_PATTERN.match(first.json()["quotation_number"])
        second_match = QUOTATION_NUMBER_PATTERN.match(second.json()["quotation_number"])
        assert first_match is not None
        assert second_match is not None
        assert int(second_match.group(2)) == int(first_match.group(2)) + 1

        assert first.json()["quotation_id"] != second.json()["quotation_id"]
        assert await _count_for_inquiry(db_session, inquiry.id) == 2

    async def test_valid_until_with_offset_keeps_same_instant(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        quotation_payload: PayloadFactory,
        valid_until: datetime,
    ) -> None:
        shanghai = timezone(timedelta(hours=8))

        response = await client.post(
            QUOTATIONS_URL,
            json=quotation_payload(
                valid_until=valid_until.astimezone(shanghai).isoformat(),
            ),
        )

        assert response.status_code == 201
        quotation = await _get_quotation(db_session, response.json()["quotation_id"])
        assert quotation.valid_until == valid_until


class TestCreateQuotationBusinessRules:
    async def test_inquiry_not_found(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        quotation_payload: PayloadFactory,
    ) -> None:
        missing_inquiry_id = uuid.uuid4()

        response = await client.post(
            QUOTATIONS_URL,
            json=quotation_payload(inquiry_id=str(missing_inquiry_id)),
        )

        assert response.status_code == 404
        assert _error_code(response) == "QUOTATION_INQUIRY_NOT_FOUND"
        assert await _count_for_inquiry(db_session, missing_inquiry_id) == 0

    async def test_valid_until_in_the_past(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        inquiry: Inquiry,
        quotation_payload: PayloadFactory,
    ) -> None:
        past = datetime.now(UTC) - timedelta(days=1)

        response = await client.post(
            QUOTATIONS_URL,
            json=quotation_payload(valid_until=past.isoformat()),
        )

        assert response.status_code == 422
        assert _error_code(response) == "QUOTATION_INVALID_VALID_UNTIL"
        assert await _count_for_inquiry(db_session, inquiry.id) == 0

    async def test_soft_deleted_inquiry_is_not_found(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        inquiry: Inquiry,
        quotation_payload: PayloadFactory,
    ) -> None:
        inquiry_id = inquiry.id
        inquiry.deleted_at = datetime.now(UTC)
        await db_session.commit()

        response = await client.post(QUOTATIONS_URL, json=quotation_payload())

        assert response.status_code == 404
        assert _error_code(response) == "QUOTATION_INQUIRY_NOT_FOUND"
        assert await _count_for_inquiry(db_session, inquiry_id) == 0


class TestCreateQuotationRequestValidation:
    async def test_inquiry_id_is_required(
        self,
        client: AsyncClient,
    ) -> None:
        response = await client.post(QUOTATIONS_URL, json={})

        assert response.status_code == 422

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("inquiry_id", "not-a-uuid"),
            ("inquiry_id", None),
            ("valid_until", "not-a-date"),
            ("valid_until", "2030-01-01T00:00:00"),
        ],
    )
    async def test_invalid_field_values(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        inquiry: Inquiry,
        quotation_payload: PayloadFactory,
        field: str,
        value: Any,
    ) -> None:
        response = await client.post(
            QUOTATIONS_URL,
            json=quotation_payload(**{field: value}),
        )

        assert response.status_code == 422
        assert await _count_for_inquiry(db_session, inquiry.id) == 0

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("status", "sent"),
            ("quotation_number", "QT-2026-999999"),
            ("created_by", str(uuid.uuid4())),
            ("current_version_id", str(uuid.uuid4())),
            ("unexpected", "value"),
        ],
    )
    async def test_unknown_fields_are_rejected(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        inquiry: Inquiry,
        quotation_payload: PayloadFactory,
        field: str,
        value: Any,
    ) -> None:
        response = await client.post(
            QUOTATIONS_URL,
            json=quotation_payload(**{field: value}),
        )

        assert response.status_code == 422
        assert await _count_for_inquiry(db_session, inquiry.id) == 0


class TestCreateQuotationAuthentication:
    async def test_requires_authentication(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
        inquiry: Inquiry,
        quotation_payload: PayloadFactory,
    ) -> None:
        response = await anonymous_client.post(
            QUOTATIONS_URL,
            json=quotation_payload(),
        )

        assert response.status_code == 401
        assert await _count_for_inquiry(db_session, inquiry.id) == 0
