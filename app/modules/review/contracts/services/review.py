import uuid
from abc import ABC, abstractmethod
from datetime import datetime

from app.modules.review.dtos.review import (
    AdminReviewItem,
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


class AbstractReviewService(ABC):
    @abstractmethod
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
    ) -> AdminReviewListResult: ...

    @abstractmethod
    async def get_by_id(self, review_id: uuid.UUID) -> AdminReviewItem: ...

    @abstractmethod
    async def get_stats(self) -> ReviewStatsResult: ...

    @abstractmethod
    async def create(self, command: CreateReviewCommand) -> AdminReviewItem: ...

    @abstractmethod
    async def update(self, command: UpdateReviewCommand) -> AdminReviewItem: ...

    @abstractmethod
    async def approve(self, command: ApproveReviewCommand) -> ReviewStatusResult: ...

    @abstractmethod
    async def reject(self, command: RejectReviewCommand) -> ReviewStatusResult: ...

    @abstractmethod
    async def set_featured(
        self,
        command: SetReviewFeaturedCommand,
    ) -> ReviewStatusResult: ...

    @abstractmethod
    async def reorder(
        self,
        command: ReorderReviewsCommand,
    ) -> ReorderReviewsResult: ...

    @abstractmethod
    async def delete(self, command: DeleteReviewCommand) -> DeleteReviewResult: ...

    @abstractmethod
    async def restore(self, command: RestoreReviewCommand) -> RestoreReviewResult: ...