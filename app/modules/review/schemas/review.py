import uuid

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    field_validator,
)

from app.core.pagination.schemas import PaginatedResponse
from app.modules.review.enums import ReviewSource, ReviewStatus


def _empty_to_none(value: str | None) -> str | None:
    return value or None


class AdminReviewResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    review_id: uuid.UUID
    reviewer_name: str
    company_name: str | None
    country: str | None
    reviewer_email: str | None
    avatar_media_id: uuid.UUID | None
    rating: int
    title: str | None
    message: str
    status: ReviewStatus
    rejection_reason: str | None
    approved_at: AwareDatetime | None
    approved_by: uuid.UUID | None
    rejected_at: AwareDatetime | None
    rejected_by: uuid.UUID | None
    is_featured: bool
    display_order: int
    source: ReviewSource
    created_by: uuid.UUID | None
    updated_by: uuid.UUID | None
    created_at: AwareDatetime
    updated_at: AwareDatetime
    deleted_at: AwareDatetime | None


class AdminReviewListResponse(PaginatedResponse[AdminReviewResponse]):
    pass


class ReviewStatsResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    total_reviews: int
    pending_count: int
    approved_count: int
    rejected_count: int
    featured_count: int


class CreateReviewRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", str_strip_whitespace=True)

    reviewer_name: str = Field(min_length=1, max_length=120)
    company_name: str | None = Field(default=None, max_length=150)
    country: str | None = Field(default=None, max_length=100)
    reviewer_email: EmailStr | None = Field(default=None, max_length=255)
    avatar_media_id: uuid.UUID | None = None
    rating: int = Field(ge=1, le=5)
    title: str | None = Field(default=None, max_length=150)
    message: str = Field(min_length=1, max_length=2000)
    is_featured: bool = False
    display_order: int = Field(default=0, ge=0)

    @field_validator("company_name", "country", "title", mode="after")
    @classmethod
    def _normalize_optional_text(cls, value: str | None) -> str | None:
        return _empty_to_none(value)

    @field_validator("reviewer_email", mode="before")
    @classmethod
    def _normalize_email(cls, value):
        if isinstance(value, str):
            value = value.strip().lower()
            return value or None
        return value


class UpdateReviewRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", str_strip_whitespace=True)

    reviewer_name: str | None = Field(default=None, min_length=1, max_length=120)
    company_name: str | None = Field(default=None, max_length=150)
    country: str | None = Field(default=None, max_length=100)
    reviewer_email: EmailStr | None = Field(default=None, max_length=255)
    avatar_media_id: uuid.UUID | None = None
    rating: int | None = Field(default=None, ge=1, le=5)
    title: str | None = Field(default=None, max_length=150)
    message: str | None = Field(default=None, min_length=1, max_length=2000)
    display_order: int | None = Field(default=None, ge=0)

    @field_validator("company_name", "country", "title", mode="after")
    @classmethod
    def _normalize_optional_text(cls, value: str | None) -> str | None:
        return _empty_to_none(value)

    @field_validator("reviewer_email", mode="before")
    @classmethod
    def _normalize_email(cls, value):
        if isinstance(value, str):
            value = value.strip().lower()
            return value or None
        return value


class RejectReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    reason: str | None = Field(default=None, min_length=1, max_length=500)


class SetReviewFeaturedRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    is_featured: bool


class ReviewOrderItemRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    review_id: uuid.UUID
    display_order: int = Field(ge=0)


class ReorderReviewsRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    items: list[ReviewOrderItemRequest] = Field(min_length=1, max_length=200)


class ReorderReviewsResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    updated_count: int


class ReviewStatusResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    review_id: uuid.UUID
    status: ReviewStatus
    is_featured: bool


class RestoreReviewResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    review_id: uuid.UUID
    restored_at: AwareDatetime