import uuid

from sqlalchemy import ColumnElement, func, or_, select

from app.core.database.repositories.base import BaseRepository
from app.core.enums.record_status import RecordStatus
from app.modules.content.contracts.repositories.faq import AbstractFaqRepository
from app.modules.content.dtos.faq import ListFaqsQuery
from app.modules.content.enums import Language
from app.modules.content.models.faq import FAQ


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class FaqRepository(
    BaseRepository[FAQ],
    AbstractFaqRepository,
):
    @staticmethod
    def _build_admin_filters(
        query: ListFaqsQuery,
    ) -> list[ColumnElement[bool]]:
        conditions: list[ColumnElement[bool]] = []

        if not query.include_deleted:
            conditions.append(FAQ.deleted_at.is_(None))

        if query.statuses:
            conditions.append(FAQ.status.in_(query.statuses))

        if query.language is not None:
            conditions.append(FAQ.language == query.language)

        category = (query.category or "").strip()
        if category:
            conditions.append(func.lower(FAQ.category) == category.lower())

        search = (query.search or "").strip()
        if search:
            pattern = f"%{_escape_like(search)}%"
            conditions.append(
                or_(
                    FAQ.question.ilike(pattern, escape="\\"),
                    FAQ.answer.ilike(pattern, escape="\\"),
                    FAQ.category.ilike(pattern, escape="\\"),
                )
            )

        return conditions

    def create(self, faq: FAQ) -> None:
        self.session.add(faq)

    async def get_by_id(
        self,
        faq_id: uuid.UUID,
    ) -> FAQ | None:
        result = await self.session.execute(
            select(FAQ).where(
                FAQ.id == faq_id,
                FAQ.deleted_at.is_(None),
            )
        )

        return result.scalar_one_or_none()

    async def get_by_id_for_update(
        self,
        faq_id: uuid.UUID,
    ) -> FAQ | None:
        result = await self.session.execute(
            select(FAQ)
            .where(
                FAQ.id == faq_id,
                FAQ.deleted_at.is_(None),
            )
            .with_for_update()
        )

        return result.scalar_one_or_none()

    async def get_by_id_for_update_including_deleted(
        self,
        faq_id: uuid.UUID,
    ) -> FAQ | None:
        result = await self.session.execute(
            select(FAQ).where(FAQ.id == faq_id).with_for_update()
        )

        return result.scalar_one_or_none()

    async def get_admin_page(
        self,
        query: ListFaqsQuery,
    ) -> tuple[list[FAQ], int]:
        conditions = self._build_admin_filters(query)

        total_items = (
            await self.session.execute(
                select(func.count(FAQ.id)).where(*conditions),
            )
        ).scalar_one()

        if total_items == 0:
            return [], 0

        result = await self.session.execute(
            select(FAQ)
            .where(*conditions)
            .order_by(
                FAQ.language.asc(),
                FAQ.category.asc(),
                FAQ.display_order.asc(),
                FAQ.created_at.desc(),
                FAQ.id.asc(),
            )
            .offset((query.page - 1) * query.page_size)
            .limit(query.page_size)
        )

        return list(result.scalars().all()), total_items

    async def list_published(
        self,
        language: Language | None = None,
    ) -> list[FAQ]:
        conditions: list[ColumnElement[bool]] = [
            FAQ.status == RecordStatus.PUBLISHED,
            FAQ.deleted_at.is_(None),
        ]

        if language is not None:
            conditions.append(FAQ.language == language)

        result = await self.session.execute(
            select(FAQ)
            .where(*conditions)
            .order_by(
                FAQ.language.asc(),
                FAQ.category.asc(),
                FAQ.display_order.asc(),
                FAQ.id.asc(),
            )
        )

        return list(result.scalars().all())

    async def list_categories(
        self,
        language: Language | None = None,
    ) -> list[str]:
        conditions: list[ColumnElement[bool]] = [FAQ.deleted_at.is_(None)]

        if language is not None:
            conditions.append(FAQ.language == language)

        result = await self.session.execute(
            select(FAQ.category).where(*conditions).distinct().order_by(FAQ.category)
        )

        return list(result.scalars().all())