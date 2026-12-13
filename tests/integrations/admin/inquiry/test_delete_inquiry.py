import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.authentication.enums import AdminUserStatus
from app.modules.inquiry.enums import InquiryStatus
from app.modules.inquiry.models.inquiry import Inquiry
from app.modules.inquiry.models.inquiry_attachment import InquiryAttachment
from app.modules.inquiry.models.inquiry_item import InquiryItem

from .conftest import (
    INQUIRIES_URL,
    AdminFactory,
    AttachmentsFactory,
    InquiryFactory,
    ItemsFactory,
    utc,
)

pytestmark = pytest.mark.asyncio


def _url(inquiry_id: uuid.UUID | str) -> str:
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


async def _inquiry_row_count(db_session: AsyncSession, inquiry_id: uuid.UUID) -> int:
    result = await db_session.execute(
        select(func.count()).select_from(Inquiry).where(Inquiry.id == inquiry_id),
    )
    return result.scalar_one()


async def _item_count(db_session: AsyncSession, inquiry_id: uuid.UUID) -> int:
    result = await db_session.execute(
        select(func.count())
        .select_from(InquiryItem)
        .where(InquiryItem.inquiry_id == inquiry_id),
    )
    return result.scalar_one()


async def _attachment_count(db_session: AsyncSession, inquiry_id: uuid.UUID) -> int:
    result = await db_session.execute(
        select(func.count())
        .select_from(InquiryAttachment)
        .where(InquiryAttachment.inquiry_id == inquiry_id),
    )
    return result.scalar_one()


class TestDeleteInquirySuccess:
    async def test_soft_deletes_inquiry(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        make_inquiry: InquiryFactory,
    ) -> None:
        inquiry = await make_inquiry()

        response = await client.delete(_url(inquiry.id))

        assert response.status_code == 204
        assert response.content == b""
        assert await _stored_deleted_at(db_session, inquiry.id) is not None

    async def test_row_is_kept_in_database(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        make_inquiry: InquiryFactory,
    ) -> None:
        inquiry = await make_inquiry()

        await client.delete(_url(inquiry.id))

        assert await _inquiry_row_count(db_session, inquiry.id) == 1

    async def test_updates_updated_at(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        make_inquiry: InquiryFactory,
    ) -> None:
        old = utc(2026, 1, 1)
        inquiry = await make_inquiry(updated_at=old)

        await client.delete(_url(inquiry.id))

        assert await _stored_updated_at(db_session, inquiry.id) > old

    async def test_deleted_at_is_set_to_current_time(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        make_inquiry: InquiryFactory,
    ) -> None:
        old = utc(2026, 1, 1)
        inquiry = await make_inquiry(created_at=old, updated_at=old)

        await client.delete(_url(inquiry.id))

        assert await _stored_deleted_at(db_session, inquiry.id) > old

    async def test_keeps_items_and_attachments(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        make_inquiry: InquiryFactory,
        add_items: ItemsFactory,
        add_attachments: AttachmentsFactory,
    ) -> None:
        inquiry = await make_inquiry()
        await add_items(inquiry, 3)
        await add_attachments(inquiry, 2)

        response = await client.delete(_url(inquiry.id))

        assert response.status_code == 204
        assert await _item_count(db_session, inquiry.id) == 3
        assert await _attachment_count(db_session, inquiry.id) == 2

    async def test_keeps_status_and_assignee(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        make_admin: AdminFactory,
        make_inquiry: InquiryFactory,
    ) -> None:
        assignee = await make_admin(status=AdminUserStatus.ACTIVE)
        inquiry = await make_inquiry(
            status=InquiryStatus.QUOTED,
            assigned_to=assignee.id,
        )

        await client.delete(_url(inquiry.id))

        row = (
            await db_session.execute(
                select(Inquiry.status, Inquiry.assigned_to).where(
                    Inquiry.id == inquiry.id
                )
            )
        ).one()
        assert row.status == InquiryStatus.QUOTED
        assert row.assigned_to == assignee.id

    @pytest.mark.parametrize("status", list(InquiryStatus), ids=lambda s: s.value)
    async def test_can_delete_inquiry_in_any_status(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        make_inquiry: InquiryFactory,
        status: InquiryStatus,
    ) -> None:
        inquiry = await make_inquiry(status=status)

        response = await client.delete(_url(inquiry.id))

        assert response.status_code == 204
        assert await _stored_deleted_at(db_session, inquiry.id) is not None

    async def test_does_not_delete_other_inquiries(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        make_inquiry: InquiryFactory,
    ) -> None:
        target = await make_inquiry()
        other = await make_inquiry()

        await client.delete(_url(target.id))

        assert await _stored_deleted_at(db_session, target.id) is not None
        assert await _stored_deleted_at(db_session, other.id) is None


class TestDeleteInquiryVisibility:
    async def test_disappears_from_list(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
    ) -> None:
        kept = await make_inquiry(inquiry_number="INQ-KEPT")
        removed = await make_inquiry(inquiry_number="INQ-REMOVED")

        await client.delete(_url(removed.id))
        response = await client.get(INQUIRIES_URL)

        body = response.json()
        assert [item["inquiry_number"] for item in body["items"]] == ["INQ-KEPT"]
        assert body["pagination"]["total_items"] == 1
        assert body["items"][0]["inquiry_id"] == str(kept.id)

    async def test_detail_returns_404_after_delete(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
    ) -> None:
        inquiry = await make_inquiry()

        await client.delete(_url(inquiry.id))
        response = await client.get(_url(inquiry.id))

        assert response.status_code == 404

    async def test_status_update_returns_404_after_delete(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
    ) -> None:
        inquiry = await make_inquiry()

        await client.delete(_url(inquiry.id))
        response = await client.patch(
            f"{_url(inquiry.id)}/status",
            json={"status": "in_progress"},
        )

        assert response.status_code == 404

    async def test_assignment_returns_404_after_delete(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
    ) -> None:
        inquiry = await make_inquiry()

        await client.delete(_url(inquiry.id))
        response = await client.patch(
            f"{_url(inquiry.id)}/assignment",
            json={"assigned_to": None},
        )

        assert response.status_code == 404


class TestDeleteInquiryNotFound:
    async def test_unknown_id(self, client: AsyncClient) -> None:
        response = await client.delete(_url(uuid.uuid4()))

        assert response.status_code == 404

    async def test_already_deleted_inquiry(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        make_inquiry: InquiryFactory,
    ) -> None:
        deleted_at = utc(2026, 1, 1)
        inquiry = await make_inquiry(deleted_at=deleted_at)

        response = await client.delete(_url(inquiry.id))

        assert response.status_code == 404
        assert await _stored_deleted_at(db_session, inquiry.id) == deleted_at

    async def test_deleting_twice_returns_404_the_second_time(
        self,
        client: AsyncClient,
        make_inquiry: InquiryFactory,
    ) -> None:
        inquiry = await make_inquiry()

        first = await client.delete(_url(inquiry.id))
        second = await client.delete(_url(inquiry.id))

        assert first.status_code == 204
        assert second.status_code == 404


class TestDeleteInquiryValidation:
    @pytest.mark.parametrize("inquiry_id", ["not-a-uuid", "123", "null"])
    async def test_invalid_uuid(
        self,
        client: AsyncClient,
        inquiry_id: str,
    ) -> None:
        response = await client.delete(_url(inquiry_id))

        assert response.status_code == 422


class TestDeleteInquiryAuth:
    async def test_requires_authentication(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
        make_inquiry: InquiryFactory,
    ) -> None:
        inquiry = await make_inquiry()

        response = await anonymous_client.delete(_url(inquiry.id))

        assert response.status_code in (401, 403)
        assert await _stored_deleted_at(db_session, inquiry.id) is None
