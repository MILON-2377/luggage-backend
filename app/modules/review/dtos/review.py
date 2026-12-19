import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal

from app.modules.review.enums import ReviewSource, ReviewStatus

ReviewSortBy = Literal["created_at", "rating", "display_order"]
ReviewSortOrder = Literal["asc", "desc"]


@dataclass(frozen=True, slots=True)
class CreateReviewCommand:
    reviewer_name: str
    company_name: str | None
    country: str | None
    reviewer_email: str | None
    avatar_media_id: uuid.UUID | None
    rating: int
    title: str | None
    message: str
    is_featured: bool
    display_order: int
    created_by: uuid.UUID


@dataclass(frozen=True, slots=True)
class UpdateReviewCommand:
    review_id: uuid.UUID
    changes: Mapping[str, Any]
    updated_by: uuid.UUID


@dataclass(frozen=True, slots=True)
class ApproveReviewCommand:
    review_id: uuid.UUID
    approved_by: uuid.UUID


@dataclass(frozen=True, slots=True)
class RejectReviewCommand:
    review_id: uuid.UUID
    rejected_by: uuid.UUID
    reason: str | None


@dataclass(frozen=True, slots=True)
class SetReviewFeaturedCommand:
    review_id: uuid.UUID
    is_featured: bool
    updated_by: uuid.UUID


@dataclass(frozen=True, slots=True)
class ReviewOrderItem:
    review_id: uuid.UUID
    display_order: int


@dataclass(frozen=True, slots=True)
class ReorderReviewsCommand:
    items: tuple[ReviewOrderItem, ...]
    updated_by: uuid.UUID


@dataclass(frozen=True, slots=True)
class DeleteReviewCommand:
    review_id: uuid.UUID
    deleted_by: uuid.UUID


@dataclass(frozen=True, slots=True)
class RestoreReviewCommand:
    review_id: uuid.UUID
    restored_by: uuid.UUID


@dataclass(frozen=True, slots=True)
class AdminReviewListFilters:
    search: str | None = None
    status: ReviewStatus | None = None
    source: ReviewSource | None = None
    rating: int | None = None
    is_featured: bool | None = None
    created_from: datetime | None = None
    created_to: datetime | None = None
    include_deleted: bool = False


@dataclass(frozen=True, slots=True)
class AdminReviewItem:
    review_id: uuid.UUID
    reviewer_name: str
    company_name: str | None
    country: str | None
    reviewer_email: str | None
    avatar_media_id: uuid.UUID | None
    rating: int
    title: str | None
    message: str
    status: str
    rejection_reason: str | None
    approved_at: datetime | None
    approved_by: uuid.UUID | None
    rejected_at: datetime | None
    rejected_by: uuid.UUID | None
    is_featured: bool
    display_order: int
    source: str
    created_by: uuid.UUID | None
    updated_by: uuid.UUID | None
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None


@dataclass(frozen=True, slots=True)
class AdminReviewListResult:
    items: tuple[AdminReviewItem, ...]
    page: int
    page_size: int
    total_items: int
    total_pages: int
    has_previous: bool
    has_next: bool


@dataclass(frozen=True, slots=True)
class ReviewStatsResult:
    total_reviews: int
    pending_count: int
    approved_count: int
    rejected_count: int
    featured_count: int


@dataclass(frozen=True, slots=True)
class ReviewStatusResult:
    review_id: uuid.UUID
    status: str
    is_featured: bool


@dataclass(frozen=True, slots=True)
class DeleteReviewResult:
    review_id: uuid.UUID
    deleted_at: datetime


@dataclass(frozen=True, slots=True)
class RestoreReviewResult:
    review_id: uuid.UUID
    restored_at: datetime


@dataclass(frozen=True, slots=True)
class ReorderReviewsResult:
    updated_count: int