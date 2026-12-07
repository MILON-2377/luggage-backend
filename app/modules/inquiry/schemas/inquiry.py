import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Any, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.core.pagination.schemas import PaginatedResponse
from app.modules.inquiry.enums import InquirySource, InquiryStatus


class ListInquiriesParams(BaseModel):
    search: Annotated[str | None, Field(min_length=1, max_length=255)] = None
    status: list[InquiryStatus] = Field(default_factory=list)
    source: InquirySource | None = None
    assigned_to: uuid.UUID | None = None
    unassigned: bool = False
    created_from: datetime | None = None
    created_to: datetime | None = None
    has_attachments: bool | None = None

    @model_validator(mode="after")
    def _validate_filters(self) -> Self:
        if self.assigned_to is not None and self.unassigned:
            raise ValueError("assigned_to and unassigned cannot be used together.")

        if (
            self.created_from is not None
            and self.created_to is not None
            and self.created_from > self.created_to
        ):
            raise ValueError("created_from must not be after created_to.")

        return self


class InquiryListItemResponse(BaseModel):
    inquiry_id: uuid.UUID
    inquiry_number: str
    customer_name: str
    company_name: str | None
    email: str
    country: str | None
    subject: str | None
    status: InquiryStatus
    source: InquirySource
    assigned_to: uuid.UUID | None
    item_count: int
    attachment_count: int
    created_at: datetime

    model_config = ConfigDict(frozen=True, from_attributes=True)


InquiryListResponse = PaginatedResponse[InquiryListItemResponse]


class InquiryDetailAssigneeResponse(BaseModel):
    admin_id: uuid.UUID
    email: str

    model_config = ConfigDict(frozen=True, from_attributes=True)


class InquiryDetailItemResponse(BaseModel):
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

    model_config = ConfigDict(frozen=True, from_attributes=True)


class InquiryDetailAttachmentResponse(BaseModel):
    id: uuid.UUID
    media_asset_id: uuid.UUID
    file_name: str
    created_at: datetime

    model_config = ConfigDict(frozen=True, from_attributes=True)


class InquiryDetailResponse(BaseModel):
    inquiry_id: uuid.UUID
    inquiry_number: str
    customer_name: str
    company_name: str | None
    email: str
    phone: str | None
    country: str | None
    subject: str | None
    message: str
    status: InquiryStatus
    source: InquirySource
    assignee: InquiryDetailAssigneeResponse | None
    ip_address: str | None
    user_agent: str | None
    created_at: datetime
    updated_at: datetime
    items: list[InquiryDetailItemResponse]
    attachments: list[InquiryDetailAttachmentResponse]

    model_config = ConfigDict(frozen=True, from_attributes=True)


class UpdateInquiryStatusRequest(BaseModel):
    status: InquiryStatus

    model_config = ConfigDict(extra="forbid")


class AssignInquiryRequest(BaseModel):
    assigned_to: uuid.UUID | None

    model_config = ConfigDict(extra="forbid")


class InquiryStatusCountResponse(BaseModel):
    status: InquiryStatus
    count: int

    model_config = ConfigDict(frozen=True, from_attributes=True)


class InquirySummaryResponse(BaseModel):
    total: int
    status_counts: list[InquiryStatusCountResponse]

    model_config = ConfigDict(frozen=True, from_attributes=True)
