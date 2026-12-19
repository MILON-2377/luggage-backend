import uuid
from dataclasses import dataclass
from datetime import datetime

from app.core.enums.record_status import RecordStatus
from app.modules.content.enums import Language


@dataclass(frozen=True, slots=True)
class ListFaqsQuery:
    page: int
    page_size: int
    search: str | None = None
    language: Language | None = None
    category: str | None = None
    statuses: tuple[RecordStatus, ...] = ()
    include_deleted: bool = False



@dataclass(frozen=True, slots=True)
class FaqResult:
    faq_id: uuid.UUID
    language: str
    category: str
    question: str
    answer: str
    display_order: int
    status: str
    created_by: uuid.UUID | None
    updated_by: uuid.UUID | None
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None


@dataclass(frozen=True, slots=True)
class FaqListResult:
    items: tuple[FaqResult, ...]
    page: int
    page_size: int
    total_items: int
    total_pages: int
    has_previous: bool
    has_next: bool


@dataclass(frozen=True, slots=True)
class CreateFaqCommand:
    language: Language
    category: str
    question: str
    answer: str
    display_order: int
    status: RecordStatus
    created_by: uuid.UUID


@dataclass(frozen=True, slots=True)
class UpdateFaqCommand:
    faq_id: uuid.UUID
    language: Language
    category: str
    question: str
    answer: str
    display_order: int
    status: RecordStatus
    updated_by: uuid.UUID


@dataclass(frozen=True, slots=True)
class DeleteFaqCommand:
    faq_id: uuid.UUID
    deleted_by: uuid.UUID


@dataclass(frozen=True, slots=True)
class RestoreFaqCommand:
    faq_id: uuid.UUID
    restored_by: uuid.UUID


@dataclass(frozen=True, slots=True)
class FaqCategoriesResult:
    categories: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class PublicFaqItem:
    faq_id: uuid.UUID
    question: str
    answer: str


@dataclass(frozen=True, slots=True)
class PublicFaqCategory:
    category: str
    items: tuple[PublicFaqItem, ...]


@dataclass(frozen=True, slots=True)
class PublicFaqListResult:
    language: str | None
    categories: tuple[PublicFaqCategory, ...]