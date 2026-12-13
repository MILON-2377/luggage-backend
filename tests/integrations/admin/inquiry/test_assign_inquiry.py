import uuid
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.authentication.enums import AdminUserStatus
from app.modules.inquiry.enums import InquiryStatus
from app.modules.inquiry.models.inquiry import Inquiry

from .conftest import (
    INQUIRIES_URL,
    AdminFactory,
    AttachmentsFactory,
    InquiryFactory,
    ItemsFactory,
    utc,
)

pytestmark = pytest.mark.asyncio

NON_ACTIVE_STATUSES = [
    status for status in AdminUserStatus if status != AdminUserStatus.ACTIVE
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
    return f"{INQUIRIES_URL}/{inquiry_id}/assignment"


async def _stored_assignee(
    db_session: AsyncSession,
    inquiry_id: uuid.UUID,
) -> uuid.UUID | None:
    result = await db_session.execute(
        select(Inquiry.assigned_to).where(Inquiry.id == inquiry_id),
    )
    return result.scalar_one()


async def _stored_updated_at(db_session: AsyncSession, inquiry_id: uuid.UUID):
    result = await db_session.execute(
        select(Inquiry.updated_at).where(Inquiry.id == inquiry_id),
    )
    return result.scalar_one()


class TestAssignInquirySuccess:
    async def test_assigns_to_active_admin(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        make_admin: AdminFactory,
        make_inquiry: InquiryFactory,
    ) -> None:
        assignee = await make_admin(status=AdminUserStatus.ACTIVE)
        inquiry = await make_inquiry()

        response = await client.patch(
            _url(inquiry.id),
            json={"assigned_to": str(assignee.id)},
        )

        assert response.status_code == 200
        assert response.json()["assignee"] == {
            "admin_id": str(assignee.id),
            "email": assignee.email,
        }
        assert await _stored_assignee(db_session, inquiry.id) == assignee.id

    async def test_reassigns_to_another_admin(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        make_admin: AdminFactory,
        make_inquiry: InquiryFactory,
    ) -> None:
        first = await make_admin(status=AdminUserStatus.ACTIVE)
        second = await make_admin(status=AdminUserStatus.ACTIVE)
        inquiry = await make_inquiry(assigned_to=first.id)

        response = await client.patch(
            _url(inquiry.id),
            json={"assigned_to": str(second.id)},
        )

        assert response.status_code == 200
        assert response.json()["assignee"]["admin_id"] == str(second.id)
        assert await _stored_assignee(db_session, inquiry.id) == second.id

    async def test_unassigns_with_null(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        make_admin: AdminFactory,
        make_inquiry: InquiryFactory,
    ) -> None:
        assignee = await make_admin(status=AdminUserStatus.ACTIVE)
        inquiry = await make_inquiry(assigned_to=assignee.id)

        response = await client.patch(
            _url(inquiry.id),
            json={"assigned_to": None},
        )

        assert response.status_code == 200
        assert response.json()["assignee"] is None
        assert await _stored_assignee(db_session, inquiry.id) is None

    async def test_unassigning_unassigned_inquiry_is_noop(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        make_inquiry: InquiryFactory,
    ) -> None:
        old = utc(2026, 1, 1)
        inquiry = await make_inquiry(updated_at=old)

        response = await client.patch(
            _url(inquiry.id),
            json={"assigned_to": None},
        )

        assert response.status_code == 200
        assert response.json()["assignee"] is None
        assert await _stored_updated_at(db_session, inquiry.id) == old

    async def test_assigning_same_admin_is_noop(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        make_admin: AdminFactory,
        make_inquiry: InquiryFactory,
    ) -> None:
        assignee = await make_admin(status=AdminUserStatus.ACTIVE)
        old = utc(2026, 1, 1)
        inquiry = await make_inquiry(assigned_to=assignee.id, updated_at=old)

        response = await client.patch(
            _url(inquiry.id),
            json={"assigned_to": str(assignee.id)},
        )

        assert response.status_code == 200
        assert response.json()["assignee"]["admin_id"] == str(assignee.id)
        assert await _stored_updated_at(db_session, inquiry.id) == old

    async def test_updates_updated_at(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        make_admin: AdminFactory,
        make_inquiry: InquiryFactory,
    ) -> None:
        assignee = await make_admin(status=AdminUserStatus.ACTIVE)
        old = utc(2026, 1, 1)
        inquiry = await make_inquiry(updated_at=old)

        await client.patch(
            _url(inquiry.id),
            json={"assigned_to": str(assignee.id)},
        )

        assert await _stored_updated_at(db_session, inquiry.id) > old

    async def test_returns_full_detail(
        self,
        client: AsyncClient,
        make_admin: AdminFactory,
        make_inquiry: InquiryFactory,
        add_items: ItemsFactory,
        add_attachments: AttachmentsFactory,
    ) -> None:
        assignee = await make_admin(status=AdminUserStatus.ACTIVE)
        inquiry = await make_inquiry(
            inquiry_number="INQ-ASSIGN-1",
            customer_name="Jane Buyer",
        )
        await add_items(inquiry, 2)
        await add_attachments(inquiry, 1)

        response = await client.patch(
            _url(inquiry.id),
            json={"assigned_to": str(assignee.id)},
        )

        assert response.status_code == 200
        body = response.json()
        assert set(body) == DETAIL_FIELDS
        assert body["inquiry_id"] == str(inquiry.id)
        assert body["inquiry_number"] == "INQ-ASSIGN-1"
        assert body["customer_name"] == "Jane Buyer"
        assert len(body["items"]) == 2
        assert len(body["attachments"]) == 1

    async def test_does_not_change_status(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        make_admin: AdminFactory,
        make_inquiry: InquiryFactory,
    ) -> None:
        assignee = await make_admin(status=AdminUserStatus.ACTIVE)
        inquiry = await make_inquiry(status=InquiryStatus.QUOTED)

        response = await client.patch(
            _url(inquiry.id),
            json={"assigned_to": str(assignee.id)},
        )

        assert response.status_code == 200
        assert response.json()["status"] == "quoted"

        stored = await db_session.execute(
            select(Inquiry.status).where(Inquiry.id == inquiry.id),
        )
        assert stored.scalar_one() == InquiryStatus.QUOTED

    async def test_does_not_change_other_inquiries(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        make_admin: AdminFactory,
        make_inquiry: InquiryFactory,
    ) -> None:
        assignee = await make_admin(status=AdminUserStatus.ACTIVE)
        target = await make_inquiry()
        other = await make_inquiry()

        await client.patch(
            _url(target.id),
            json={"assigned_to": str(assignee.id)},
        )

        assert await _stored_assignee(db_session, target.id) == assignee.id
        assert await _stored_assignee(db_session, other.id) is None

    async def test_can_unassign_when_current_assignee_is_disabled(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        make_admin: AdminFactory,
        make_inquiry: InquiryFactory,
    ) -> None:
        disabled = await make_admin(status=AdminUserStatus.DISABLED)
        inquiry = await make_inquiry(assigned_to=disabled.id)

        response = await client.patch(
            _url(inquiry.id),
            json={"assigned_to": None},
        )

        assert response.status_code == 200
        assert await _stored_assignee(db_session, inquiry.id) is None

    async def test_assigned_inquiry_matches_list_filter(
        self,
        client: AsyncClient,
        make_admin: AdminFactory,
        make_inquiry: InquiryFactory,
    ) -> None:
        assignee = await make_admin(status=AdminUserStatus.ACTIVE)
        inquiry = await make_inquiry(inquiry_number="INQ-FILTER-ME")
        await make_inquiry(inquiry_number="INQ-NOT-ME")

        await client.patch(
            _url(inquiry.id),
            json={"assigned_to": str(assignee.id)},
        )
        response = await client.get(
            INQUIRIES_URL,
            params={"assigned_to": str(assignee.id)},
        )

        assert [item["inquiry_number"] for item in response.json()["items"]] == [
            "INQ-FILTER-ME"
        ]


class TestAssignInquiryBusinessRules:
    async def test_assignee_not_found(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        make_inquiry: InquiryFactory,
    ) -> None:
        inquiry = await make_inquiry()

        response = await client.patch(
            _url(inquiry.id),
            json={"assigned_to": str(uuid.uuid4())},
        )

        assert response.status_code == 404
        assert await _stored_assignee(db_session, inquiry.id) is None

    async def test_soft_deleted_assignee_is_not_found(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        make_admin: AdminFactory,
        make_inquiry: InquiryFactory,
    ) -> None:
        deleted = await make_admin(
            status=AdminUserStatus.ACTIVE,
            deleted_at=utc(2026, 1, 1),
        )
        inquiry = await make_inquiry()

        response = await client.patch(
            _url(inquiry.id),
            json={"assigned_to": str(deleted.id)},
        )

        assert response.status_code == 404
        assert await _stored_assignee(db_session, inquiry.id) is None

    @pytest.mark.parametrize(
        "admin_status",
        NON_ACTIVE_STATUSES,
        ids=[status.value for status in NON_ACTIVE_STATUSES],
    )
    async def test_non_active_assignee_is_rejected(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        make_admin: AdminFactory,
        make_inquiry: InquiryFactory,
        admin_status: AdminUserStatus,
    ) -> None:
        assignee = await make_admin(status=admin_status)
        inquiry = await make_inquiry()

        response = await client.patch(
            _url(inquiry.id),
            json={"assigned_to": str(assignee.id)},
        )

        assert response.status_code == 422
        assert await _stored_assignee(db_session, inquiry.id) is None

    async def test_failed_reassignment_keeps_previous_assignee(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        make_admin: AdminFactory,
        make_inquiry: InquiryFactory,
    ) -> None:
        current = await make_admin(status=AdminUserStatus.ACTIVE)
        suspended = await make_admin(status=AdminUserStatus.SUSPENDED)
        old = utc(2026, 1, 1)
        inquiry = await make_inquiry(assigned_to=current.id, updated_at=old)

        response = await client.patch(
            _url(inquiry.id),
            json={"assigned_to": str(suspended.id)},
        )

        assert response.status_code == 422
        assert await _stored_assignee(db_session, inquiry.id) == current.id
        assert await _stored_updated_at(db_session, inquiry.id) == old

    async def test_resaving_same_disabled_assignee_is_noop(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        make_admin: AdminFactory,
        make_inquiry: InquiryFactory,
    ) -> None:
        disabled = await make_admin(status=AdminUserStatus.DISABLED)
        inquiry = await make_inquiry(assigned_to=disabled.id)

        response = await client.patch(
            _url(inquiry.id),
            json={"assigned_to": str(disabled.id)},
        )

        assert response.status_code == 200
        assert await _stored_assignee(db_session, inquiry.id) == disabled.id


class TestAssignInquiryNotFound:
    async def test_unknown_inquiry(
        self,
        client: AsyncClient,
        make_admin: AdminFactory,
    ) -> None:
        assignee = await make_admin(status=AdminUserStatus.ACTIVE)

        response = await client.patch(
            _url(uuid.uuid4()),
            json={"assigned_to": str(assignee.id)},
        )

        assert response.status_code == 404

    async def test_soft_deleted_inquiry(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        make_admin: AdminFactory,
        make_inquiry: InquiryFactory,
    ) -> None:
        assignee = await make_admin(status=AdminUserStatus.ACTIVE)
        inquiry = await make_inquiry(deleted_at=utc(2026, 1, 1))

        response = await client.patch(
            _url(inquiry.id),
            json={"assigned_to": str(assignee.id)},
        )

        assert response.status_code == 404
        assert await _stored_assignee(db_session, inquiry.id) is None

    async def test_unknown_inquiry_with_unknown_assignee_reports_inquiry(
        self,
        client: AsyncClient,
    ) -> None:
        response = await client.patch(
            _url(uuid.uuid4()),
            json={"assigned_to": str(uuid.uuid4())},
        )

        assert response.status_code == 404
        assert "Inquiry" in response.json()["error"]["message"]


class TestAssignInquiryValidation:
    @pytest.mark.parametrize("inquiry_id", ["not-a-uuid", "123", "null"])
    async def test_invalid_inquiry_uuid(
        self,
        client: AsyncClient,
        inquiry_id: str,
    ) -> None:
        response = await client.patch(
            _url(inquiry_id),
            json={"assigned_to": None},
        )

        assert response.status_code == 422

    @pytest.mark.parametrize(
        "payload",
        [
            {},
            {"assigned_to": "not-a-uuid"},
            {"assigned_to": ""},
            {"assigned_to": 1},
            {"assigned_to": [str(uuid.uuid4())]},
            {"assigned_to": None, "unexpected": "value"},
        ],
    )
    async def test_invalid_payload(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        make_admin: AdminFactory,
        make_inquiry: InquiryFactory,
        payload: dict[str, Any],
    ) -> None:
        assignee = await make_admin(status=AdminUserStatus.ACTIVE)
        inquiry = await make_inquiry(assigned_to=assignee.id)

        response = await client.patch(_url(inquiry.id), json=payload)

        assert response.status_code == 422
        assert await _stored_assignee(db_session, inquiry.id) == assignee.id

    async def test_empty_body(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
    ) -> None:
        inquiry = await make_inquiry()

        response = await client.patch(_url(inquiry.id))

        assert response.status_code == 422


class TestAssignInquiryAuth:
    async def test_requires_authentication(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
        make_admin: AdminFactory,
        make_inquiry: InquiryFactory,
    ) -> None:
        assignee = await make_admin(status=AdminUserStatus.ACTIVE)
        inquiry = await make_inquiry()

        response = await anonymous_client.patch(
            _url(inquiry.id),
            json={"assigned_to": str(assignee.id)},
        )

        assert response.status_code in (401, 403)
        assert await _stored_assignee(db_session, inquiry.id) is None
