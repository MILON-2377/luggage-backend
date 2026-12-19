
import uuid
from datetime import UTC, datetime
from math import ceil

from app.core.contracts.database.unit_of_work import AbstractUnitOfWork
from app.core.contracts.generators.id_generator import AbstractIDGenerator
from app.modules.review.contracts.repositories.review import (
    AbstractReviewRepository,
)
from app.modules.review.contracts.services.review import AbstractReviewService
from app.modules.review.dtos.review import (
    AdminReviewItem,
    AdminReviewListFilters,
    AdminReviewListResult,
    ApproveReviewCommand,
    CreateReviewCommand,
    DeleteReviewCommand,
    DeleteReviewResult,
    RejectReviewCommand,
    ReorderReviewsCommand,
    ReorderReviewsResult,
    RestoreReviewCommand,
    RestoreReviewResult,
    ReviewSortBy,
    ReviewSortOrder,
    ReviewStatsResult,
    ReviewStatusResult,
    SetReviewFeaturedCommand,
    UpdateReviewCommand,
)
from app.modules.review.enums import ReviewSource, ReviewStatus
from app.modules.review.errors.review import (
    ReviewAvatarNotFoundError,
    ReviewCannotBeFeaturedError,
    ReviewInvalidDateRangeError,
    ReviewInvalidReorderError,
    ReviewInvalidStatusError,
    ReviewInvalidUpdateError,
    ReviewNotFoundError,
)
from app.modules.review.models.review import Review

UPDATABLE_FIELDS = frozenset(
    {
        "reviewer_name",
        "company_name",
        "country",
        "reviewer_email",
        "avatar_media_id",
        "rating",
        "title",
        "message",
        "display_order",
    }
)

NON_NULLABLE_FIELDS = frozenset(
    {
        "reviewer_name",
        "rating",
        "message",
        "display_order",
    }
)


class ReviewService(AbstractReviewService):
    def __init__(
        self,
        uow: AbstractUnitOfWork,
        id_generator: AbstractIDGenerator,
    ) -> None:
        self.uow = uow
        self.id_generator = id_generator

    # ------------------------------------------------------------------
    # Admin: queries
    # ------------------------------------------------------------------

    async def list_reviews(
        self,
        page: int,
        page_size: int,
        search: str | None = None,
        status: ReviewStatus | None = None,
        source: ReviewSource | None = None,
        rating: int | None = None,
        is_featured: bool | None = None,
        created_from: datetime | None = None,
        created_to: datetime | None = None,
        include_deleted: bool = False,
        sort_by: ReviewSortBy = "created_at",
        sort_order: ReviewSortOrder = "desc",
    ) -> AdminReviewListResult:
        if (
            created_from is not None
            and created_to is not None
            and created_from > created_to
        ):
            raise ReviewInvalidDateRangeError()

        repository = self.uow.get_repository(AbstractReviewRepository)

        filters = AdminReviewListFilters(
            search=search.strip() if search and search.strip() else None,
            status=status,
            source=source,
            rating=rating,
            is_featured=is_featured,
            created_from=created_from,
            created_to=created_to,
            include_deleted=include_deleted,
        )

        reviews, total_items = await repository.get_admin_page(
            offset=(page - 1) * page_size,
            limit=page_size,
            filters=filters,
            sort_by=sort_by,
            sort_order=sort_order,
        )

        total_pages = ceil(total_items / page_size) if total_items else 0

        return AdminReviewListResult(
            items=tuple(self._to_admin_item(review) for review in reviews),
            page=page,
            page_size=page_size,
            total_items=total_items,
            total_pages=total_pages,
            has_previous=page > 1,
            has_next=page < total_pages,
        )

    async def get_by_id(self, review_id: uuid.UUID) -> AdminReviewItem:
        repository = self.uow.get_repository(AbstractReviewRepository)

        review = await repository.get_by_id(review_id)

        if review is None:
            raise ReviewNotFoundError(str(review_id))

        return self._to_admin_item(review)

    async def get_stats(self) -> ReviewStatsResult:
        repository = self.uow.get_repository(AbstractReviewRepository)

        status_counts, featured_count = await repository.get_stats()

        return ReviewStatsResult(
            total_reviews=sum(status_counts.values()),
            pending_count=status_counts.get(ReviewStatus.PENDING, 0),
            approved_count=status_counts.get(ReviewStatus.APPROVED, 0),
            rejected_count=status_counts.get(ReviewStatus.REJECTED, 0),
            featured_count=featured_count,
        )

    # ------------------------------------------------------------------
    # Admin: commands
    # ------------------------------------------------------------------

    async def create(self, command: CreateReviewCommand) -> AdminReviewItem:
        repository = self.uow.get_repository(AbstractReviewRepository)

        if command.avatar_media_id is not None:
            await self._ensure_avatar_usable(repository, command.avatar_media_id)

        now = datetime.now(UTC)

        review = Review(
            id=self.id_generator.generate(),
            reviewer_name=command.reviewer_name,
            company_name=command.company_name,
            country=command.country,
            reviewer_email=command.reviewer_email,
            avatar_media_id=command.avatar_media_id,
            rating=command.rating,
            title=command.title,
            message=command.message,
            status=ReviewStatus.APPROVED,
            approved_at=now,
            approved_by=command.created_by,
            is_featured=command.is_featured,
            display_order=command.display_order,
            source=ReviewSource.ADMIN,
            created_by=command.created_by,
            updated_by=command.created_by,
        )

        repository.create(review)

        await self.uow.flush()
        await self.uow.refresh(review)

        return self._to_admin_item(review)

    async def update(self, command: UpdateReviewCommand) -> AdminReviewItem:
        repository = self.uow.get_repository(AbstractReviewRepository)

        invalid_fields = [
            field for field in command.changes if field not in UPDATABLE_FIELDS
        ]
        if invalid_fields:
            raise ReviewInvalidUpdateError(invalid_fields)

        null_fields = [
            field
            for field, value in command.changes.items()
            if value is None and field in NON_NULLABLE_FIELDS
        ]
        if null_fields:
            raise ReviewInvalidUpdateError(null_fields)

        review = await repository.get_by_id_for_update(command.review_id)

        if review is None:
            raise ReviewNotFoundError(str(command.review_id))

        avatar_media_id = command.changes.get("avatar_media_id")
        if avatar_media_id is not None and avatar_media_id != review.avatar_media_id:
            await self._ensure_avatar_usable(repository, avatar_media_id)

        for field, value in command.changes.items():
            setattr(review, field, value)

        review.updated_by = command.updated_by

        await self.uow.flush()
        await self.uow.refresh(review)

        return self._to_admin_item(review)

    async def approve(self, command: ApproveReviewCommand) -> ReviewStatusResult:
        repository = self.uow.get_repository(AbstractReviewRepository)

        review = await repository.get_by_id_for_update(command.review_id)

        if review is None:
            raise ReviewNotFoundError(str(command.review_id))

        if review.status == ReviewStatus.APPROVED:
            raise ReviewInvalidStatusError("Review is already approved")

        review.status = ReviewStatus.APPROVED
        review.approved_at = datetime.now(UTC)
        review.approved_by = command.approved_by
        review.rejected_at = None
        review.rejected_by = None
        review.rejection_reason = None
        review.updated_by = command.approved_by

        await self.uow.flush()

        return ReviewStatusResult(
            review_id=review.id,
            status=review.status.value,
            is_featured=review.is_featured,
        )

    async def reject(self, command: RejectReviewCommand) -> ReviewStatusResult:
        repository = self.uow.get_repository(AbstractReviewRepository)

        review = await repository.get_by_id_for_update(command.review_id)

        if review is None:
            raise ReviewNotFoundError(str(command.review_id))

        if review.status == ReviewStatus.REJECTED:
            raise ReviewInvalidStatusError("Review is already rejected")

        review.status = ReviewStatus.REJECTED
        review.rejected_at = datetime.now(UTC)
        review.rejected_by = command.rejected_by
        review.rejection_reason = command.reason
        review.approved_at = None
        review.approved_by = None
        review.is_featured = False
        review.updated_by = command.rejected_by

        await self.uow.flush()

        return ReviewStatusResult(
            review_id=review.id,
            status=review.status.value,
            is_featured=review.is_featured,
        )

    async def set_featured(
        self,
        command: SetReviewFeaturedCommand,
    ) -> ReviewStatusResult:
        repository = self.uow.get_repository(AbstractReviewRepository)

        review = await repository.get_by_id_for_update(command.review_id)

        if review is None:
            raise ReviewNotFoundError(str(command.review_id))

        if command.is_featured and review.status != ReviewStatus.APPROVED:
            raise ReviewCannotBeFeaturedError()

        review.is_featured = command.is_featured
        review.updated_by = command.updated_by

        await self.uow.flush()

        return ReviewStatusResult(
            review_id=review.id,
            status=review.status.value,
            is_featured=review.is_featured,
        )

    async def reorder(
        self,
        command: ReorderReviewsCommand,
    ) -> ReorderReviewsResult:
        repository = self.uow.get_repository(AbstractReviewRepository)

        review_ids = [item.review_id for item in command.items]

        if len(set(review_ids)) != len(review_ids):
            raise ReviewInvalidReorderError("Duplicate review ids in reorder request")

        reviews = await repository.get_by_ids_for_update(review_ids)

        if len(reviews) != len(review_ids):
            raise ReviewInvalidReorderError("One or more reviews were not found")

        if any(review.status != ReviewStatus.APPROVED for review in reviews):
            raise ReviewInvalidReorderError("Only approved reviews can be reordered")

        order_by_id = {item.review_id: item.display_order for item in command.items}

        for review in reviews:
            review.display_order = order_by_id[review.id]
            review.updated_by = command.updated_by

        await self.uow.flush()

        return ReorderReviewsResult(updated_count=len(reviews))

    async def delete(self, command: DeleteReviewCommand) -> DeleteReviewResult:
        repository = self.uow.get_repository(AbstractReviewRepository)

        review = await repository.get_by_id_for_update(command.review_id)

        if review is None:
            raise ReviewNotFoundError(str(command.review_id))

        now = datetime.now(UTC)

        await repository.soft_delete(review=review, deleted_at=now)

        review.is_featured = False
        review.updated_by = command.deleted_by

        await self.uow.flush()

        return DeleteReviewResult(
            review_id=review.id,
            deleted_at=now,
        )

    async def restore(self, command: RestoreReviewCommand) -> RestoreReviewResult:
        repository = self.uow.get_repository(AbstractReviewRepository)

        review = await repository.get_by_id_for_update_including_deleted(
            command.review_id,
        )

        if review is None:
            raise ReviewNotFoundError(str(command.review_id))

        now = datetime.now(UTC)

        if review.deleted_at is not None:
            review.deleted_at = None
            review.updated_by = command.restored_by

            await self.uow.flush()

        return RestoreReviewResult(
            review_id=review.id,
            restored_at=now,
        )

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    async def _ensure_avatar_usable(
        repository: AbstractReviewRepository,
        media_asset_id: uuid.UUID,
    ) -> None:
        if not await repository.media_asset_is_usable(media_asset_id):
            raise ReviewAvatarNotFoundError(str(media_asset_id))

    @staticmethod
    def _to_admin_item(review: Review) -> AdminReviewItem:
        return AdminReviewItem(
            review_id=review.id,
            reviewer_name=review.reviewer_name,
            company_name=review.company_name,
            country=review.country,
            reviewer_email=review.reviewer_email,
            avatar_media_id=review.avatar_media_id,
            rating=review.rating,
            title=review.title,
            message=review.message,
            status=review.status.value,
            rejection_reason=review.rejection_reason,
            approved_at=review.approved_at,
            approved_by=review.approved_by,
            rejected_at=review.rejected_at,
            rejected_by=review.rejected_by,
            is_featured=review.is_featured,
            display_order=review.display_order,
            source=review.source.value,
            created_by=review.created_by,
            updated_by=review.updated_by,
            created_at=review.created_at,
            updated_at=review.updated_at,
            deleted_at=review.deleted_at,
        )
