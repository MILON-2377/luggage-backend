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
from app.modules.review.enums import ReviewStatus


def _empty_to_none(value: str | None) -> str | None:
    return value or None


class SubmitReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    reviewer_name: str = Field(min_length=1, max_length=120)
    company_name: str | None = Field(default=None, max_length=150)
    country: str | None = Field(default=None, max_length=100)
    reviewer_email: EmailStr | None = Field(default=None, max_length=255)
    rating: int = Field(ge=1, le=5)
    title: str | None = Field(default=None, max_length=150)
    message: str = Field(min_length=10, max_length=2000)
    website: str | None = Field(default=None, max_length=200)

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


class SubmitReviewResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    review_id: uuid.UUID
    status: ReviewStatus


class PublicReviewItemResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    review_id: uuid.UUID
    reviewer_name: str
    company_name: str | None
    country: str | None
    avatar_media_id: uuid.UUID | None
    rating: int
    title: str | None
    message: str
    is_featured: bool
    created_at: AwareDatetime


class PublicReviewListResponse(PaginatedResponse[PublicReviewItemResponse]):
    pass


class ReviewSummaryResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    total_reviews: int
    average_rating: float | None
    rating_counts: dict[int, int]