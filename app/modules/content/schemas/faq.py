import uuid
from typing import Annotated

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from app.core.enums.record_status import RecordStatus
from app.core.pagination.schemas import PaginatedResponse
from app.modules.content.enums import Language

MAX_FAQ_ANSWER_LENGTH = 10000


class CreateFaqRequest(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        str_strip_whitespace=True,
    )

    language: Language = Language.EN
    category: Annotated[str, Field(min_length=1, max_length=100)]
    question: Annotated[str, Field(min_length=1, max_length=500)]
    answer: Annotated[str, Field(min_length=1, max_length=MAX_FAQ_ANSWER_LENGTH)]
    display_order: Annotated[int, Field(ge=0, le=100000)] = 0
    status: RecordStatus = RecordStatus.DRAFT


class UpdateFaqRequest(CreateFaqRequest):
    pass


class FaqResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    faq_id: uuid.UUID
    language: Language
    category: str
    question: str
    answer: str
    display_order: int
    status: RecordStatus
    created_by: uuid.UUID | None
    updated_by: uuid.UUID | None
    created_at: AwareDatetime
    updated_at: AwareDatetime
    deleted_at: AwareDatetime | None


class FaqListResponse(PaginatedResponse[FaqResponse]):
    pass


class FaqCategoriesResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    categories: list[str]


class PublicFaqItemResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    faq_id: uuid.UUID
    question: str
    answer: str


class PublicFaqCategoryResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    category: str
    items: list[PublicFaqItemResponse]


class PublicFaqListResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    language: Language | None
    categories: list[PublicFaqCategoryResponse]