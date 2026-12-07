import uuid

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
    return f"{INQUIRIES_URL}/{inquiry_id}/restore"


def _detail_url(inquiry_id: uuid.UUID | str) -> str:
    return f"{INQUIRIES_URL}/{inquiry_id}"


async def _stored_deleted_at(db_session: AsyncSession, inquiry_id: uuid.UUID):
    result = await db_session.execute(
        select(Inquiry.deleted_at).where(Inquiry.id == inquiry_id),
    )
    return result.scalar_one()


async def _stored_updated_at(db_session: AsyncSession, inquiry_id: uuid.UUID):
    result = await db_session.execute(
        select(Inquiry.updated_at).where(Inquiry.id == inquiry_id),
    )
    return result.scalar_one()


class TestRestoreInquirySuccess:
    async def test_restores_soft_deleted_inquiry(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        make_inquiry: InquiryFactory,
    ) -> None:
        inquiry = await make_inquiry(deleted_at=utc(2026, 1, 1))

        response = await client.post(_url(inquiry.id))

        assert response.status_code == 200
        assert await _stored_deleted_at(db_session, inquiry.id) is None

    async def test_returns_full_detail(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
        add_items: ItemsFactory,
        add_attachments: AttachmentsFactory,
    ) -> None:
        inquiry = await make_inquiry(
            inquiry_number="INQ-RESTORE-1",
            customer_name="Jane Buyer",
            deleted_at=utc(2026, 1, 1),
        )
        await add_items(inquiry, 2)
        await add_attachments(inquiry, 1)

        response = await client.post(_url(inquiry.id))

        assert response.status_code == 200
        body = response.json()
        assert set(body) == DETAIL_FIELDS
        assert body["inquiry_id"] == str(inquiry.id)
        assert body["inquiry_number"] == "INQ-RESTORE-1"
        assert body["customer_name"] == "Jane Buyer"
        assert len(body["items"]) == 2
        assert len(body["attachments"]) == 1

    async def test_updates_updated_at(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        make_inquiry: InquiryFactory,
    ) -> None:
        old = utc(2026, 1, 1)
        inquiry = await make_inquiry(deleted_at=old, updated_at=old)

        await client.post(_url(inquiry.id))

        assert await _stored_updated_at(db_session, inquiry.id) > old

    async def test_keeps_status_and_assignee(
        self,
        client: AsyncClient,
        make_admin: AdminFactory,
        make_inquiry: InquiryFactory,
    ) -> None:
        assignee = await make_admin(status=AdminUserStatus.ACTIVE)
        inquiry = await make_inquiry(
            status=InquiryStatus.QUOTED,
            assigned_to=assignee.id,
            deleted_at=utc(2026, 1, 1),
        )

        response = await client.post(_url(inquiry.id))

        body = response.json()
        assert body["status"] == "quoted"
        assert body["assignee"]["admin_id"] == str(assignee.id)

    @pytest.mark.parametrize("status", list(InquiryStatus), ids=lambda s: s.value)
    async def test_restores_inquiry_in_any_status(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
        status: InquiryStatus,
    ) -> None:
        inquiry = await make_inquiry(status=status, deleted_at=utc(2026, 1, 1))

        response = await client.post(_url(inquiry.id))

        assert response.status_code == 200
        assert response.json()["status"] == status.value

    async def test_does_not_restore_other_inquiries(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        make_inquiry: InquiryFactory,
    ) -> None:
        target = await make_inquiry(deleted_at=utc(2026, 1, 1))
        other = await make_inquiry(deleted_at=utc(2026, 1, 1))

        await client.post(_url(target.id))

        assert await _stored_deleted_at(db_session, target.id) is None
        assert await _stored_deleted_at(db_session, other.id) is not None


class TestRestoreInquiryVisibility:
    async def test_reappears_in_list(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
    ) -> None:
        inquiry = await make_inquiry(
            inquiry_number="INQ-BACK",
            deleted_at=utc(2026, 1, 1),
        )

        hidden = await client.get(INQUIRIES_URL)
        await client.post(_url(inquiry.id))
        visible = await client.get(INQUIRIES_URL)

        assert hidden.json()["items"] == []
        assert [item["inquiry_number"] for item in visible.json()["items"]] == [
            "INQ-BACK"
        ]
        assert visible.json()["pagination"]["total_items"] == 1

    async def test_detail_works_again(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
    ) -> None:
        inquiry = await make_inquiry(deleted_at=utc(2026, 1, 1))

        before = await client.get(_detail_url(inquiry.id))
        await client.post(_url(inquiry.id))
        after = await client.get(_detail_url(inquiry.id))

        assert before.status_code == 404
        assert after.status_code == 200

    async def test_can_be_updated_again_after_restore(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
    ) -> None:
        inquiry = await make_inquiry(deleted_at=utc(2026, 1, 1))

        await client.post(_url(inquiry.id))
        response = await client.patch(
            f"{_detail_url(inquiry.id)}/status",
            json={"status": "in_progress"},
        )

        assert response.status_code == 200
        assert response.json()["status"] == "in_progress"

    async def test_delete_and_restore_round_trip(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        make_inquiry: InquiryFactory,
    ) -> None:
        inquiry = await make_inquiry()

        deleted = await client.delete(_detail_url(inquiry.id))
        restored = await client.post(_url(inquiry.id))
        deleted_again = await client.delete(_detail_url(inquiry.id))

        assert deleted.status_code == 204
        assert restored.status_code == 200
        assert deleted_again.status_code == 204
        assert await _stored_deleted_at(db_session, inquiry.id) is not None


class TestRestoreInquiryBusinessRules:
    async def test_active_inquiry_cannot_be_restored(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        make_inquiry: InquiryFactory,
    ) -> None:
        old = utc(2026, 1, 1)
        inquiry = await make_inquiry(updated_at=old)

        response = await client.post(_url(inquiry.id))

        assert response.status_code == 409
        assert await _stored_updated_at(db_session, inquiry.id) == old

    async def test_restoring_twice_returns_409_the_second_time(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
    ) -> None:
        inquiry = await make_inquiry(deleted_at=utc(2026, 1, 1))

        first = await client.post(_url(inquiry.id))
        second = await client.post(_url(inquiry.id))

        assert first.status_code == 200
        assert second.status_code == 409


class TestRestoreInquiryNotFound:
    async def test_unknown_id(self, client: AsyncClient) -> None:
        response = await client.post(_url(uuid.uuid4()))

        assert response.status_code == 404


class TestRestoreInquiryValidation:
    @pytest.mark.parametrize("inquiry_id", ["not-a-uuid", "123", "null"])
    async def test_invalid_uuid(
        self,
        client: AsyncClient,
        inquiry_id: str,
    ) -> None:
        response = await client.post(_url(inquiry_id))

        assert response.status_code == 422


class TestRestoreInquiryAuth:
    async def test_requires_authentication(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
        make_inquiry: InquiryFactory,
    ) -> None:
        inquiry = await make_inquiry(deleted_at=utc(2026, 1, 1))

        response = await anonymous_client.post(_url(inquiry.id))

        assert response.status_code in (401, 403)
        assert await _stored_deleted_at(db_session, inquiry.id) is not None
