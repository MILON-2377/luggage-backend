import itertools
import uuid
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.inquiry.enums import InquiryStatus
from app.modules.inquiry.models.inquiry import Inquiry

from .conftest import (
    INQUIRIES_URL,
    AttachmentsFactory,
    InquiryFactory,
    ItemsFactory,
    utc,
)

pytestmark = pytest.mark.asyncio

ALLOWED_TRANSITIONS: list[tuple[InquiryStatus, InquiryStatus]] = [
    (InquiryStatus.NEW, InquiryStatus.IN_PROGRESS),
    (InquiryStatus.NEW, InquiryStatus.SPAM),
    (InquiryStatus.NEW, InquiryStatus.CLOSED),
    (InquiryStatus.IN_PROGRESS, InquiryStatus.QUOTED),
    (InquiryStatus.IN_PROGRESS, InquiryStatus.LOST),
    (InquiryStatus.IN_PROGRESS, InquiryStatus.SPAM),
    (InquiryStatus.IN_PROGRESS, InquiryStatus.CLOSED),
    (InquiryStatus.QUOTED, InquiryStatus.IN_PROGRESS),
    (InquiryStatus.QUOTED, InquiryStatus.WON),
    (InquiryStatus.QUOTED, InquiryStatus.LOST),
    (InquiryStatus.QUOTED, InquiryStatus.CLOSED),
    (InquiryStatus.WON, InquiryStatus.CLOSED),
    (InquiryStatus.LOST, InquiryStatus.IN_PROGRESS),
    (InquiryStatus.LOST, InquiryStatus.CLOSED),
    (InquiryStatus.SPAM, InquiryStatus.NEW),
    (InquiryStatus.CLOSED, InquiryStatus.IN_PROGRESS),
]

FORBIDDEN_TRANSITIONS: list[tuple[InquiryStatus, InquiryStatus]] = [
    pair
    for pair in itertools.product(InquiryStatus, repeat=2)
    if pair not in ALLOWED_TRANSITIONS
]

DETAIL_FIELDS = {
    "inquiry_id",
    "inquiry_number",
    "customer_name",
    "company_name",
    "email",
    "phone",
    "country",
    "subject",
    "message",
    "status",
    "source",
    "assignee",
    "ip_address",
    "user_agent",
    "created_at",
    "updated_at",
    "items",
    "attachments",
}


def _url(inquiry_id: uuid.UUID | str) -> str:
    return f"{INQUIRIES_URL}/{inquiry_id}/status"


def _pair_ids(pairs: list[tuple[InquiryStatus, InquiryStatus]]) -> list[str]:
    return [f"{current.value}->{requested.value}" for current, requested in pairs]


async def _stored_status(
    db_session: AsyncSession,
    inquiry_id: uuid.UUID,
) -> InquiryStatus:
    result = await db_session.execute(
        select(Inquiry.status).where(Inquiry.id == inquiry_id),
    )
    return result.scalar_one()


async def _stored_updated_at(db_session: AsyncSession, inquiry_id: uuid.UUID):
    result = await db_session.execute(
        select(Inquiry.updated_at).where(Inquiry.id == inquiry_id),
    )
    return result.scalar_one()


class TestUpdateInquiryStatusSuccess:
    @pytest.mark.parametrize(
        ("current", "requested"),
        ALLOWED_TRANSITIONS,
        ids=_pair_ids(ALLOWED_TRANSITIONS),
    )
    async def test_allowed_transition(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        make_inquiry: InquiryFactory,
        current: InquiryStatus,
        requested: InquiryStatus,
    ) -> None:
        inquiry = await make_inquiry(status=current)

        response = await client.patch(
            _url(inquiry.id),
            json={"status": requested.value},
        )

        assert response.status_code == 200
        assert response.json()["status"] == requested.value
        assert await _stored_status(db_session, inquiry.id) == requested

    async def test_returns_full_detail(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
        add_items: ItemsFactory,
        add_attachments: AttachmentsFactory,
    ) -> None:
        inquiry = await make_inquiry(
            inquiry_number="INQ-STATUS-1",
            customer_name="Jane Buyer",
        )
        await add_items(inquiry, 2)
        await add_attachments(inquiry, 1)

        response = await client.patch(
            _url(inquiry.id),
            json={"status": "in_progress"},
        )

        assert response.status_code == 200
        body = response.json()
        assert set(body) == DETAIL_FIELDS
        assert body["inquiry_id"] == str(inquiry.id)
        assert body["inquiry_number"] == "INQ-STATUS-1"
        assert body["customer_name"] == "Jane Buyer"
        assert body["status"] == "in_progress"
        assert len(body["items"]) == 2
        assert len(body["attachments"]) == 1

    async def test_updates_updated_at(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        make_inquiry: InquiryFactory,
    ) -> None:
        old = utc(2026, 1, 1)
        inquiry = await make_inquiry(updated_at=old)

        response = await client.patch(
            _url(inquiry.id),
            json={"status": "in_progress"},
        )

        assert response.status_code == 200
        assert await _stored_updated_at(db_session, inquiry.id) > old

    async def test_does_not_change_other_fields(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        make_inquiry: InquiryFactory,
    ) -> None:
        inquiry = await make_inquiry(
            customer_name="Jane Buyer",
            company_name="Acme Corp",
            subject="Bulk order",
        )

        await client.patch(_url(inquiry.id), json={"status": "in_progress"})

        row = (
            await db_session.execute(
                select(
                    Inquiry.customer_name,
                    Inquiry.company_name,
                    Inquiry.subject,
                    Inquiry.message,
                ).where(Inquiry.id == inquiry.id)
            )
        ).one()
        assert row.customer_name == "Jane Buyer"
        assert row.company_name == "Acme Corp"
        assert row.subject == "Bulk order"
        assert row.message == "Please send a quote."

    async def test_does_not_change_other_inquiries(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        make_inquiry: InquiryFactory,
    ) -> None:
        target = await make_inquiry()
        other = await make_inquiry()

        await client.patch(_url(target.id), json={"status": "in_progress"})

        assert await _stored_status(db_session, target.id) == InquiryStatus.IN_PROGRESS
        assert await _stored_status(db_session, other.id) == InquiryStatus.NEW

    async def test_full_lifecycle(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        make_inquiry: InquiryFactory,
    ) -> None:
        inquiry = await make_inquiry()

        for step in ("in_progress", "quoted", "won", "closed"):
            response = await client.patch(_url(inquiry.id), json={"status": step})
            assert response.status_code == 200
            assert response.json()["status"] == step

        assert await _stored_status(db_session, inquiry.id) == InquiryStatus.CLOSED

    async def test_spam_can_be_unmarked(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
    ) -> None:
        inquiry = await make_inquiry()

        marked = await client.patch(_url(inquiry.id), json={"status": "spam"})
        restored = await client.patch(_url(inquiry.id), json={"status": "new"})

        assert marked.status_code == 200
        assert restored.status_code == 200
        assert restored.json()["status"] == "new"


class TestUpdateInquiryStatusBusinessRules:
    @pytest.mark.parametrize(
        ("current", "requested"),
        FORBIDDEN_TRANSITIONS,
        ids=_pair_ids(FORBIDDEN_TRANSITIONS),
    )
    async def test_forbidden_transition(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        make_inquiry: InquiryFactory,
        current: InquiryStatus,
        requested: InquiryStatus,
    ) -> None:
        inquiry = await make_inquiry(status=current)

        response = await client.patch(
            _url(inquiry.id),
            json={"status": requested.value},
        )

        assert response.status_code == 409
        assert await _stored_status(db_session, inquiry.id) == current

    async def test_same_status_is_rejected(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
    ) -> None:
        inquiry = await make_inquiry(status=InquiryStatus.QUOTED)

        response = await client.patch(_url(inquiry.id), json={"status": "quoted"})

        assert response.status_code == 409

    async def test_rejected_transition_does_not_touch_updated_at(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        make_inquiry: InquiryFactory,
    ) -> None:
        old = utc(2026, 1, 1)
        inquiry = await make_inquiry(updated_at=old)

        response = await client.patch(_url(inquiry.id), json={"status": "won"})

        assert response.status_code == 409
        assert await _stored_updated_at(db_session, inquiry.id) == old

    async def test_terminal_win_cannot_go_back_to_new(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
    ) -> None:
        inquiry = await make_inquiry(status=InquiryStatus.WON)

        response = await client.patch(_url(inquiry.id), json={"status": "new"})

        assert response.status_code == 409


class TestUpdateInquiryStatusNotFound:
    async def test_unknown_id(self, client: AsyncClient) -> None:
        response = await client.patch(
            _url(uuid.uuid4()),
            json={"status": "in_progress"},
        )

        assert response.status_code == 404

    async def test_soft_deleted_inquiry(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        make_inquiry: InquiryFactory,
    ) -> None:
        inquiry = await make_inquiry(deleted_at=utc(2026, 1, 1))

        response = await client.patch(
            _url(inquiry.id),
            json={"status": "in_progress"},
        )

        assert response.status_code == 404
        assert await _stored_status(db_session, inquiry.id) == InquiryStatus.NEW


class TestUpdateInquiryStatusValidation:
    @pytest.mark.parametrize("inquiry_id", ["not-a-uuid", "123", "null"])
    async def test_invalid_uuid(
        self,
        client: AsyncClient,
        inquiry_id: str,
    ) -> None:
        response = await client.patch(
            _url(inquiry_id),
            json={"status": "in_progress"},
        )

        assert response.status_code == 422

    @pytest.mark.parametrize(
        "payload",
        [
            {},
            {"status": None},
            {"status": ""},
            {"status": "not-a-status"},
            {"status": "IN_PROGRESS"},
            {"status": 1},
            {"status": ["in_progress"]},
            {"status": "in_progress", "unexpected": "value"},
        ],
    )
    async def test_invalid_payload(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        make_inquiry: InquiryFactory,
        payload: dict[str, Any],
    ) -> None:
        inquiry = await make_inquiry()

        response = await client.patch(_url(inquiry.id), json=payload)

        assert response.status_code == 422
        assert await _stored_status(db_session, inquiry.id) == InquiryStatus.NEW

    async def test_empty_body(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
    ) -> None:
        inquiry = await make_inquiry()

        response = await client.patch(_url(inquiry.id))

        assert response.status_code == 422


class TestUpdateInquiryStatusAuth:
    async def test_requires_authentication(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
        make_inquiry: InquiryFactory,
    ) -> None:
        inquiry = await make_inquiry()

        response = await anonymous_client.patch(
            _url(inquiry.id),
            json={"status": "in_progress"},
        )

        assert response.status_code in (401, 403)
        assert await _stored_status(db_session, inquiry.id) == InquiryStatus.NEW
