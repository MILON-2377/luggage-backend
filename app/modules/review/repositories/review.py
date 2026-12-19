import uuid
from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import exists, func, or_, select

from app.core.database.repositories.base import BaseRepository
from app.modules.media.enums import MediaStatus
from app.modules.media.models.media_asset import MediaAsset
from app.modules.review.contracts.repositories.review import (
    AbstractReviewRepository,
)
from app.modules.review.dtos.public_review import PublicReviewListFilters
from app.modules.review.dtos.review import (
    AdminReviewListFilters,
    ReviewSortBy,
    ReviewSortOrder,
)
from app.modules.review.enums import ReviewSource, ReviewStatus
from app.modules.review.models.review import Review


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class ReviewRepository(
    BaseRepository[Review],
    AbstractReviewRepository,
):
    def create(self, review: Review) -> None:
        self.session.add(review)

    async def get_by_id(self, review_id: uuid.UUID) -> Review | None:
        statement = select(Review).where(
            Review.id == review_id,
            Review.deleted_at.is_(None),
        )
        result = await self.session.execute(statement)
        return result.scalar_one_or_none()

    async def get_by_id_for_update(self, review_id: uuid.UUID) -> Review | None:
        statement = (
            select(Review)
            .where(
                Review.id == review_id,
                Review.deleted_at.is_(None),
            )
            .with_for_update()
        )
        result = await self.session.execute(statement)
        return result.scalar_one_or_none()

    async def get_by_id_for_update_including_deleted(
        self,
        review_id: uuid.UUID,
    ) -> Review | None:
        statement = select(Review).where(Review.id == review_id).with_for_update()
        result = await self.session.execute(statement)
        return result.scalar_one_or_none()

    async def get_by_ids_for_update(
        self,
        review_ids: Sequence[uuid.UUID],
    ) -> list[Review]:
        if not review_ids:
            return []

        statement = (
            select(Review)
            .where(
                Review.id.in_(review_ids),
                Review.deleted_at.is_(None),
            )
            .order_by(Review.id.asc())
            .with_for_update()
        )
        result = await self.session.execute(statement)
        return list(result.scalars().all())

    async def count_submissions_by_ip_hash(
        self,
        ip_hash: str,
        since: datetime,
    ) -> int:
        statement = (
            select(func.count())
            .select_from(Review)
            .where(
                Review.ip_hash == ip_hash,
                Review.source == ReviewSource.PUBLIC,
                Review.created_at >= since,
            )
        )
        result = await self.session.execute(statement)
        return int(result.scalar_one())

    async def get_public_page(
        self,
        offset: int,
        limit: int,
        filters: PublicReviewListFilters,
    ) -> tuple[list[Review], int]:
        conditions = self._build_public_conditions(filters)

        count_statement = select(func.count()).select_from(Review).where(*conditions)
        total_items = int((await self.session.execute(count_statement)).scalar_one())

        if total_items == 0:
            return [], 0

        statement = (
            select(Review)
            .where(*conditions)
            .order_by(
                Review.display_order.asc(),
                Review.created_at.desc(),
                Review.id.desc(),
            )
            .offset(offset)
            .limit(limit)
        )
        result = await self.session.execute(statement)
        return list(result.scalars().all()), total_items

    @staticmethod
    def _build_public_conditions(filters: PublicReviewListFilters) -> list:
        conditions: list = [
            Review.status == ReviewStatus.APPROVED,
            Review.deleted_at.is_(None),
        ]

        if filters.featured_only:
            conditions.append(Review.is_featured.is_(True))

        if filters.min_rating is not None:
            conditions.append(Review.rating >= filters.min_rating)

        return conditions

    async def get_public_rating_counts(self) -> dict[int, int]:
        statement = (
            select(Review.rating, func.count())
            .where(
                Review.status == ReviewStatus.APPROVED,
                Review.deleted_at.is_(None),
            )
            .group_by(Review.rating)
        )
        result = await self.session.execute(statement)
        return {int(rating): int(count) for rating, count in result.all()}

    async def get_admin_page(
        self,
        offset: int,
        limit: int,
        filters: AdminReviewListFilters,
        sort_by: ReviewSortBy,
        sort_order: ReviewSortOrder,
    ) -> tuple[list[Review], int]:
        conditions = self._build_admin_conditions(filters)

        count_statement = select(func.count()).select_from(Review).where(*conditions)
        total_items = int((await self.session.execute(count_statement)).scalar_one())

        if total_items == 0:
            return [], 0

        sort_columns = {
            "created_at": Review.created_at,
            "rating": Review.rating,
            "display_order": Review.display_order,
        }
        column = sort_columns[sort_by]
        ordering = column.asc() if sort_order == "asc" else column.desc()

        statement = (
            select(Review)
            .where(*conditions)
            .order_by(ordering, Review.id.asc())
            .offset(offset)
            .limit(limit)
        )
        result = await self.session.execute(statement)
        return list(result.scalars().all()), total_items

    @staticmethod
    def _build_admin_conditions(filters: AdminReviewListFilters) -> list:
        conditions: list = []

        if not filters.include_deleted:
            conditions.append(Review.deleted_at.is_(None))

        if filters.status is not None:
            conditions.append(Review.status == filters.status)

        if filters.source is not None:
            conditions.append(Review.source == filters.source)

        if filters.rating is not None:
            conditions.append(Review.rating == filters.rating)

        if filters.is_featured is not None:
            conditions.append(Review.is_featured.is_(filters.is_featured))

        if filters.created_from is not None:
            conditions.append(Review.created_at >= filters.created_from)

        if filters.created_to is not None:
            conditions.append(Review.created_at <= filters.created_to)

        if filters.search:
            pattern = f"%{_escape_like(filters.search)}%"
            conditions.append(
                or_(
                    Review.reviewer_name.ilike(pattern, escape="\\"),
                    Review.company_name.ilike(pattern, escape="\\"),
                    Review.reviewer_email.ilike(pattern, escape="\\"),
                    Review.title.ilike(pattern, escape="\\"),
                    Review.message.ilike(pattern, escape="\\"),
                )
            )

        return conditions

    async def get_stats(self) -> tuple[dict[ReviewStatus, int], int]:
        status_statement = (
            select(Review.status, func.count())
            .where(Review.deleted_at.is_(None))
            .group_by(Review.status)
        )
        status_result = await self.session.execute(status_statement)
        status_counts = {status: int(count) for status, count in status_result.all()}

        featured_statement = (
            select(func.count())
            .select_from(Review)
            .where(
                Review.deleted_at.is_(None),
                Review.status == ReviewStatus.APPROVED,
                Review.is_featured.is_(True),
            )
        )
        featured_count = int(
            (await self.session.execute(featured_statement)).scalar_one()
        )

        return status_counts, featured_count

    async def soft_delete(self, review: Review, deleted_at: datetime) -> None:
        review.deleted_at = deleted_at

    async def media_asset_is_usable(self, media_asset_id: uuid.UUID) -> bool:
        unusable_statuses = (
            MediaStatus("pending"),
            MediaStatus("deletion_pending"),
            MediaStatus("deleted"),
        )

        statement = select(
            exists().where(
                MediaAsset.id == media_asset_id,
                MediaAsset.deleted_at.is_(None),
                MediaAsset.status.not_in(unusable_statuses),
            )
        )
        result = await self.session.execute(statement)
        return bool(result.scalar_one())