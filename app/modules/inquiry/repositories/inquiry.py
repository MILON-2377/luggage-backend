import uuid

from sqlalchemy import ColumnElement, exists, func, or_, select
from sqlalchemy.orm import selectinload

from app.core.database.repositories.base import BaseRepository
from app.modules.inquiry.contracts.repositories.inquiry import (
    AbstractInquiryRepository,
    InquiryListRow,
)
from app.modules.inquiry.dtos.inquiry import ListInquiriesQuery
from app.modules.inquiry.enums import InquiryStatus
from app.modules.inquiry.models.inquiry import Inquiry
from app.modules.inquiry.models.inquiry_attachment import InquiryAttachment
from app.modules.inquiry.models.inquiry_item import InquiryItem


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class InquiryRepository(
    BaseRepository[Inquiry],
    AbstractInquiryRepository,
):
    async def get_attachment(
        self,
        inquiry_id: uuid.UUID,
        attachment_id: uuid.UUID,
    ) -> InquiryAttachment | None:
        result = await self.session.execute(
            select(InquiryAttachment).where(
                InquiryAttachment.id == attachment_id,
                InquiryAttachment.inquiry_id == inquiry_id,
            )
        )

        return result.scalar_one_or_none()

    @staticmethod
    def _build_admin_filters(
        query: ListInquiriesQuery,
    ) -> list[ColumnElement[bool]]:
        conditions: list[ColumnElement[bool]] = [Inquiry.deleted_at.is_(None)]

        if query.statuses:
            conditions.append(Inquiry.status.in_(query.statuses))

        if query.source is not None:
            conditions.append(Inquiry.source == query.source)

        if query.assigned_to is not None:
            conditions.append(Inquiry.assigned_to == query.assigned_to)
        elif query.unassigned:
            conditions.append(Inquiry.assigned_to.is_(None))

        if query.created_from is not None:
            conditions.append(Inquiry.created_at >= query.created_from)

        if query.created_to is not None:
            conditions.append(Inquiry.created_at <= query.created_to)

        if query.has_attachments is not None:
            has_attachment = exists().where(
                InquiryAttachment.inquiry_id == Inquiry.id,
            )
            conditions.append(
                has_attachment if query.has_attachments else ~has_attachment
            )

        search = (query.search or "").strip()
        if search:
            pattern = f"%{_escape_like(search)}%"
            conditions.append(
                or_(
                    Inquiry.inquiry_number.ilike(pattern, escape="\\"),
                    Inquiry.customer_name.ilike(pattern, escape="\\"),
                    Inquiry.company_name.ilike(pattern, escape="\\"),
                    func.lower(Inquiry.email).like(
                        pattern.lower(),
                        escape="\\",
                    ),
                )
            )

        return conditions

    async def get_admin_page(
        self,
        query: ListInquiriesQuery,
    ) -> tuple[list[InquiryListRow], int]:
        conditions = self._build_admin_filters(query)

        item_count = (
            select(func.count(InquiryItem.id))
            .where(InquiryItem.inquiry_id == Inquiry.id)
            .correlate(Inquiry)
            .scalar_subquery()
        )

        attachment_count = (
            select(func.count(InquiryAttachment.id))
            .where(InquiryAttachment.inquiry_id == Inquiry.id)
            .correlate(Inquiry)
            .scalar_subquery()
        )

        total_items = (
            await self.session.execute(
                select(func.count(Inquiry.id)).where(*conditions),
            )
        ).scalar_one()

        if total_items == 0:
            return [], 0

        result = await self.session.execute(
            select(
                Inquiry,
                item_count.label("item_count"),
                attachment_count.label("attachment_count"),
            )
            .where(*conditions)
            .order_by(Inquiry.created_at.desc(), Inquiry.id.desc())
            .offset((query.page - 1) * query.page_size)
            .limit(query.page_size)
        )

        rows = [
            InquiryListRow(
                inquiry=inquiry,
                item_count=items,
                attachment_count=attachments,
            )
            for inquiry, items, attachments in result.all()
        ]

        return rows, total_items

    async def get_admin_detail(
        self,
        inquiry_id: uuid.UUID,
    ) -> Inquiry | None:
        result = await self.session.execute(
            select(Inquiry)
            .where(
                Inquiry.id == inquiry_id,
                Inquiry.deleted_at.is_(None),
            )
            .options(
                selectinload(Inquiry.items),
                selectinload(Inquiry.attachments),
                selectinload(Inquiry.assignee),
            )
        )

        return result.scalar_one_or_none()

    async def get_by_id_for_update(
        self,
        inquiry_id: uuid.UUID,
    ) -> Inquiry | None:
        result = await self.session.execute(
            select(Inquiry)
            .where(
                Inquiry.id == inquiry_id,
                Inquiry.deleted_at.is_(None),
            )
            .with_for_update()
        )

        return result.scalar_one_or_none()

    async def get_by_id_for_update_including_deleted(
        self,
        inquiry_id: uuid.UUID,
    ) -> Inquiry | None:
        result = await self.session.execute(
            select(Inquiry).where(Inquiry.id == inquiry_id).with_for_update()
        )

        return result.scalar_one_or_none()

    async def get_status_counts(self) -> dict[InquiryStatus, int]:
        result = await self.session.execute(
            select(Inquiry.status, func.count(Inquiry.id))
            .where(Inquiry.deleted_at.is_(None))
            .group_by(Inquiry.status)
        )

        return {status: count for status, count in result.all()}

    async def inquiry_number_exists(
        self,
        inquiry_number: str,
    ) -> bool:
        result = await self.session.execute(
            select(
                exists().where(Inquiry.inquiry_number == inquiry_number),
            )
        )

        return result.scalar_one()
