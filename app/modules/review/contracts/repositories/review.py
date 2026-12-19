import uuid
from abc import abstractmethod
from collections.abc import Sequence
from datetime import datetime

from app.core.contracts.database.repository import AbstractRepository
from app.modules.review.dtos.public_review import PublicReviewListFilters
from app.modules.review.dtos.review import (
    AdminReviewListFilters,
    ReviewSortBy,
    ReviewSortOrder,
)
from app.modules.review.enums import ReviewStatus
from app.modules.review.models.review import Review


class AbstractReviewRepository(AbstractRepository):
    @abstractmethod
    def create(self, review: Review) -> None:
        raise NotImplementedError

    @abstractmethod
    async def get_by_id(self, review_id: uuid.UUID) -> Review | None:
        """Non-deleted review, no lock."""

    @abstractmethod
    async def get_by_id_for_update(self, review_id: uuid.UUID) -> Review | None:
        """Non-deleted review, row locked."""

    @abstractmethod
    async def get_by_id_for_update_including_deleted(
        self,
        review_id: uuid.UUID,
    ) -> Review | None:
        raise NotImplementedError

    @abstractmethod
    async def get_by_ids_for_update(
        self,
        review_ids: Sequence[uuid.UUID],
    ) -> list[Review]:
        """Non-deleted reviews, rows locked in a stable order (avoids deadlocks)."""

    @abstractmethod
    async def count_submissions_by_ip_hash(
        self,
        ip_hash: str,
        since: datetime,
    ) -> int:
        """Public submissions from this IP since `since`, deleted rows included."""

    @abstractmethod
    async def get_public_page(
        self,
        offset: int,
        limit: int,
        filters: PublicReviewListFilters,
    ) -> tuple[list[Review], int]:
        raise NotImplementedError

    @abstractmethod
    async def get_public_rating_counts(self) -> dict[int, int]:
        """Approved, non-deleted reviews grouped by rating (only ratings that exist)."""

    @abstractmethod
    async def get_admin_page(
        self,
        offset: int,
        limit: int,
        filters: AdminReviewListFilters,
        sort_by: ReviewSortBy,
        sort_order: ReviewSortOrder,
    ) -> tuple[list[Review], int]:
        raise NotImplementedError

    @abstractmethod
    async def get_stats(self) -> tuple[dict[ReviewStatus, int], int]:
        """Returns (counts by status, featured count) for non-deleted reviews."""

    @abstractmethod
    async def soft_delete(self, review: Review, deleted_at: datetime) -> None:
        raise NotImplementedError

    @abstractmethod
    async def media_asset_is_usable(self, media_asset_id: uuid.UUID) -> bool:
        raise NotImplementedError