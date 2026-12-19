import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class SubmitReviewCommand:
    reviewer_name: str
    company_name: str | None
    country: str | None
    reviewer_email: str | None
    rating: int
    title: str | None
    message: str
    ip_hash: str | None


@dataclass(frozen=True, slots=True)
class PublicReviewListFilters:
    featured_only: bool = False
    min_rating: int | None = None


@dataclass(frozen=True, slots=True)
class SubmitReviewResult:
    review_id: uuid.UUID
    status: str


@dataclass(frozen=True, slots=True)
class PublicReviewItem:
    review_id: uuid.UUID
    reviewer_name: str
    company_name: str | None
    country: str | None
    avatar_media_id: uuid.UUID | None
    rating: int
    title: str | None
    message: str
    is_featured: bool
    created_at: datetime


@dataclass(frozen=True, slots=True)
class PublicReviewListResult:
    items: tuple[PublicReviewItem, ...]
    page: int
    page_size: int
    total_items: int
    total_pages: int
    has_previous: bool
    has_next: bool


@dataclass(frozen=True, slots=True)
class ReviewSummaryResult:
    total_reviews: int
    average_rating: float | None
    rating_counts: Mapping[int, int]