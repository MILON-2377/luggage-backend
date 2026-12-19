import uuid
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any

from app.modules.inquiry.enums import InquirySource, InquiryStatus


@dataclass(frozen=True, slots=True)
class ListInquiriesQuery:
    page: int
    page_size: int
    search: str | None = None
    statuses: tuple[InquiryStatus, ...] = ()
    source: InquirySource | None = None
    assigned_to: uuid.UUID | None = None
    unassigned: bool = False
    created_from: datetime | None = None
    created_to: datetime | None = None
    has_attachments: bool | None = None


@dataclass(frozen=True, slots=True)
class InquiryListItem:
    inquiry_id: uuid.UUID
    inquiry_number: str
    customer_name: str
    company_name: str | None
    email: str
    country: str | None
    subject: str | None
    status: str
    source: str
    assigned_to: uuid.UUID | None
    item_count: int
    attachment_count: int
    created_at: datetime


@dataclass(frozen=True, slots=True)
class InquiryListResult:
    items: tuple[InquiryListItem, ...]
    page: int
    page_size: int
    total_items: int
    total_pages: int
    has_previous: bool
    has_next: bool


@dataclass(frozen=True, slots=True)
class InquiryDetailAssignee:
    admin_id: uuid.UUID
    email: str


@dataclass(frozen=True, slots=True)
class InquiryDetailItem:
    id: uuid.UUID
    product_id: uuid.UUID | None
    product_variant_id: uuid.UUID | None
    product_name: str
    product_code: str | None
    quantity: int
    target_price: Decimal | None
    currency: str | None
    specifications: dict[str, Any] | None
    created_at: datetime


@dataclass(frozen=True, slots=True)
class InquiryDetailAttachment:
    id: uuid.UUID
    media_asset_id: uuid.UUID
    file_name: str
    created_at: datetime


@dataclass(frozen=True, slots=True)
class InquiryDetailResult:
    inquiry_id: uuid.UUID
    inquiry_number: str
    customer_name: str
    company_name: str | None
    email: str
    phone: str | None
    country: str | None
    subject: str | None
    message: str
    status: str
    source: str
    assignee: InquiryDetailAssignee | None
    ip_address: str | None
    user_agent: str | None
    created_at: datetime
    updated_at: datetime
    items: tuple[InquiryDetailItem, ...]
    attachments: tuple[InquiryDetailAttachment, ...]


@dataclass(frozen=True, slots=True)
class InquiryAttachmentDownloadResult:
    url: str

@dataclass(frozen=True, slots=True)
class UpdateInquiryStatusCommand:
    inquiry_id: uuid.UUID
    status: InquiryStatus


@dataclass(frozen=True, slots=True)
class AssignInquiryCommand:
    inquiry_id: uuid.UUID
    assigned_to: uuid.UUID | None


@dataclass(frozen=True, slots=True)
class InquiryStatusCount:
    status: InquiryStatus
    count: int


@dataclass(frozen=True, slots=True)
class InquirySummaryResult:
    total: int
    status_counts: tuple[InquiryStatusCount, ...]
