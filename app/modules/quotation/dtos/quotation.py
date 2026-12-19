import uuid
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Literal

from app.modules.quotation.enums import AcceptanceMethod, QuotationStatus
from app.modules.quotation.enums.change_request_status import (
    ChangeRequestStatus,
)
from app.modules.quotation.enums.rejection_method import RejectionMethod


@dataclass(frozen=True, slots=True)
class CreateQuotationCommand:
    inquiry_id: uuid.UUID
    valid_until: datetime | None
    created_by: uuid.UUID


@dataclass(frozen=True, slots=True)
class CreateQuotationResult:
    quotation_id: uuid.UUID
    inquiry_id: uuid.UUID
    quotation_number: str
    status: str
    valid_until: datetime | None


@dataclass(frozen=True, slots=True)
class DuplicateQuotationCommand:
    quotation_id: uuid.UUID
    valid_until: datetime | None
    created_by: uuid.UUID


@dataclass(frozen=True, slots=True)
class DuplicateQuotationResult:
    quotation_id: uuid.UUID
    source_quotation_id: uuid.UUID
    inquiry_id: uuid.UUID
    quotation_number: str
    status: str
    valid_until: datetime | None


@dataclass(frozen=True, slots=True)
class QuotationInquiryResult:
    inquiry_id: uuid.UUID
    inquiry_number: str
    customer_name: str
    company_name: str | None
    email: str
    phone: str | None
    country: str | None
    subject: str | None
    message: str


@dataclass(frozen=True, slots=True)
class QuotationItemResult:
    item_id: uuid.UUID
    product_id: uuid.UUID | None
    product_variant_id: uuid.UUID | None
    product_name: str
    product_code: str | None
    description: str | None
    quantity: int
    unit_price: Decimal
    discount_amount: Decimal
    total_price: Decimal
    specifications: dict | None


@dataclass(frozen=True, slots=True)
class QuotationVersionResult:
    version_id: uuid.UUID
    version_number: int
    subtotal: Decimal
    discount_amount: Decimal
    shipping_cost: Decimal
    tax_amount: Decimal
    total_amount: Decimal
    currency: str
    payment_terms: str | None
    delivery_terms: str | None
    notes: str | None
    created_at: datetime
    items: tuple[QuotationItemResult, ...]


@dataclass(frozen=True, slots=True)
class GetQuotationDetailResult:
    quotation_id: uuid.UUID
    inquiry: QuotationInquiryResult
    quotation_number: str
    status: str
    valid_until: datetime | None
    current_version: QuotationVersionResult | None
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True, slots=True)
class CreateQuotationVersionItemCommand:
    product_id: uuid.UUID | None
    product_variant_id: uuid.UUID | None
    product_name: str
    product_code: str | None
    description: str | None
    quantity: int
    unit_price: Decimal
    discount_amount: Decimal
    specifications: dict | None


@dataclass(frozen=True, slots=True)
class CreateQuotationVersionCommand:
    quotation_id: uuid.UUID
    discount_amount: Decimal
    shipping_cost: Decimal
    tax_amount: Decimal
    currency: str
    payment_terms: str | None
    delivery_terms: str | None
    notes: str | None
    items: tuple[CreateQuotationVersionItemCommand, ...]
    created_by: uuid.UUID


@dataclass(frozen=True, slots=True)
class CreateQuotationVersionResult:
    quotation_id: uuid.UUID
    version_id: uuid.UUID
    version_number: int
    subtotal: Decimal
    discount_amount: Decimal
    shipping_cost: Decimal
    tax_amount: Decimal
    total_amount: Decimal
    currency: str


@dataclass(frozen=True, slots=True)
class UpdateQuotationVersionCommand:
    quotation_id: uuid.UUID
    discount_amount: Decimal
    shipping_cost: Decimal
    tax_amount: Decimal
    currency: str
    payment_terms: str | None
    delivery_terms: str | None
    notes: str | None
    items: tuple[CreateQuotationVersionItemCommand, ...]


@dataclass(frozen=True, slots=True)
class UpdateQuotationVersionResult:
    quotation_id: uuid.UUID
    version_id: uuid.UUID
    version_number: int
    subtotal: Decimal
    discount_amount: Decimal
    shipping_cost: Decimal
    tax_amount: Decimal
    total_amount: Decimal
    currency: str


@dataclass(frozen=True, slots=True)
class SetCurrentQuotationVersionCommand:
    quotation_id: uuid.UUID
    version_id: uuid.UUID
    changed_by: uuid.UUID


@dataclass(frozen=True, slots=True)
class SetCurrentQuotationVersionResult:
    quotation_id: uuid.UUID
    version_id: uuid.UUID
    version_number: int
    previous_version_id: uuid.UUID | None


@dataclass(frozen=True, slots=True)
class SendQuotationCommand:
    quotation_id: uuid.UUID
    sent_by: uuid.UUID


@dataclass(frozen=True, slots=True)
class SendQuotationResult:
    quotation_id: uuid.UUID
    quotation_number: str
    recipient_email: str
    status: str
    access_url: str
    expires_at: datetime


QuotationSortBy = Literal["created_at", "valid_until", "quotation_number"]
SortOrder = Literal["asc", "desc"]


@dataclass(frozen=True, slots=True)
class QuotationListFilters:
    search: str | None
    status: "QuotationStatus | None"
    inquiry_id: uuid.UUID | None
    created_from: datetime | None
    created_to: datetime | None
    expiring_between: tuple[datetime, datetime] | None
    include_deleted: bool


@dataclass(frozen=True, slots=True)
class QuotationListItem:
    quotation_id: uuid.UUID
    quotation_number: str
    status: str
    inquiry_id: uuid.UUID
    inquiry_number: str
    customer_name: str
    company_name: str | None
    valid_until: datetime | None
    current_version_number: int | None
    currency: str | None
    total_amount: Decimal | None
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None


@dataclass(frozen=True, slots=True)
class QuotationListResult:
    items: tuple[QuotationListItem, ...]
    page: int
    page_size: int
    total_items: int
    total_pages: int
    has_previous: bool
    has_next: bool


@dataclass(frozen=True, slots=True)
class QuotationStatsResult:
    total_quotations: int
    draft_count: int
    sent_count: int
    accepted_count: int
    rejected_count: int
    expired_count: int
    cancelled_count: int
    expiring_within_7_days: int


@dataclass(frozen=True, slots=True)
class UpdateQuotationCommand:
    quotation_id: uuid.UUID
    valid_until: datetime


@dataclass(frozen=True, slots=True)
class UpdateQuotationResult:
    quotation_id: uuid.UUID
    valid_until: datetime


@dataclass(frozen=True, slots=True)
class DeleteQuotationCommand:
    quotation_id: uuid.UUID
    deleted_by: uuid.UUID


@dataclass(frozen=True, slots=True)
class DeleteQuotationResult:
    quotation_id: uuid.UUID
    deleted_at: datetime


@dataclass(frozen=True, slots=True)
class RestoreQuotationCommand:
    quotation_id: uuid.UUID
    restored_by: uuid.UUID


@dataclass(frozen=True, slots=True)
class RestoreQuotationResult:
    quotation_id: uuid.UUID
    restored_at: datetime


@dataclass(frozen=True, slots=True)
class GetInquiryQuotationsQuery:
    inquiry_id: uuid.UUID


@dataclass(frozen=True, slots=True)
class InquiryQuotationListItem:
    quotation_id: uuid.UUID
    quotation_number: str
    status: str
    valid_until: datetime | None
    current_version_number: int | None
    currency: str | None
    total_amount: Decimal | None
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True, slots=True)
class GetInquiryQuotationsResult:
    inquiry_id: uuid.UUID
    items: tuple[InquiryQuotationListItem, ...]
    total_items: int


@dataclass(frozen=True, slots=True)
class GetQuotationVersionsQuery:
    quotation_id: uuid.UUID


@dataclass(frozen=True, slots=True)
class GetQuotationVersionsResult:
    quotation_id: uuid.UUID
    versions: tuple[QuotationVersionResult, ...]
    total_items: int


@dataclass(frozen=True, slots=True)
class GetQuotationVersionQuery:
    quotation_id: uuid.UUID
    version_id: uuid.UUID


@dataclass(frozen=True, slots=True)
class GetQuotationVersionResult:
    quotation_id: uuid.UUID
    version: QuotationVersionResult


@dataclass(frozen=True, slots=True)
class ExtendQuotationValidityCommand:
    quotation_id: uuid.UUID
    valid_until: datetime
    extended_by: uuid.UUID


@dataclass(frozen=True, slots=True)
class ExtendQuotationValidityResult:
    quotation_id: uuid.UUID
    quotation_number: str
    status: str
    previous_valid_until: datetime | None
    valid_until: datetime


@dataclass(frozen=True, slots=True)
class CancelQuotationCommand:
    quotation_id: uuid.UUID
    cancelled_by: uuid.UUID
    reason: str | None


@dataclass(frozen=True, slots=True)
class CancelQuotationResult:
    quotation_id: uuid.UUID
    quotation_number: str
    status: str
    previous_status: str


@dataclass(frozen=True, slots=True)
class GetQuotationAccessTokensQuery:
    quotation_id: uuid.UUID


@dataclass(frozen=True, slots=True)
class QuotationAccessTokenItem:
    token_id: uuid.UUID
    expires_at: datetime
    last_accessed_at: datetime | None
    revoked_at: datetime | None
    created_at: datetime


@dataclass(frozen=True, slots=True)
class GetQuotationAccessTokensResult:
    quotation_id: uuid.UUID
    items: tuple[QuotationAccessTokenItem, ...]
    total_items: int


@dataclass(frozen=True, slots=True)
class CreateQuotationAccessTokenCommand:
    quotation_id: uuid.UUID
    created_by: uuid.UUID


@dataclass(frozen=True, slots=True)
class CreateQuotationAccessTokenResult:
    quotation_id: uuid.UUID
    token_id: uuid.UUID
    access_token: str
    expires_at: datetime
    created_at: datetime


@dataclass(frozen=True, slots=True)
class AcceptQuotationCommand:
    quotation_id: uuid.UUID
    accepted_by_name: str
    accepted_by_email: str
    acceptance_method: AcceptanceMethod
    recorded_by: uuid.UUID


@dataclass(frozen=True, slots=True)
class AcceptQuotationResult:
    quotation_id: uuid.UUID
    quotation_number: str
    status: str
    acceptance_id: uuid.UUID
    quotation_version_id: uuid.UUID
    accepted_by_name: str
    accepted_by_email: str
    acceptance_method: str
    accepted_at: datetime


@dataclass(frozen=True, slots=True)
class RejectQuotationCommand:
    quotation_id: uuid.UUID
    rejected_by_name: str
    rejected_by_email: str
    rejection_method: RejectionMethod
    reason: str | None
    recorded_by: uuid.UUID


@dataclass(frozen=True, slots=True)
class RejectQuotationResult:
    quotation_id: uuid.UUID
    quotation_number: str
    status: str
    rejection_id: uuid.UUID
    quotation_version_id: uuid.UUID
    rejected_by_name: str
    rejected_by_email: str
    rejection_method: str
    reason: str | None
    rejected_at: datetime


@dataclass(frozen=True, slots=True)
class RevokeQuotationAccessTokenCommand:
    quotation_id: uuid.UUID
    token_id: uuid.UUID
    revoked_by: uuid.UUID


@dataclass(frozen=True, slots=True)
class RevokeAllQuotationAccessTokensCommand:
    quotation_id: uuid.UUID
    revoked_by: uuid.UUID


@dataclass(frozen=True, slots=True)
class GetQuotationActivitiesQuery:
    quotation_id: uuid.UUID


@dataclass(frozen=True, slots=True)
class QuotationActivityItem:
    activity_id: uuid.UUID
    action: str
    actor_type: str
    actor_admin_id: uuid.UUID | None
    metadata: dict | None
    created_at: datetime


@dataclass(frozen=True, slots=True)
class GetQuotationActivitiesResult:
    quotation_id: uuid.UUID
    items: tuple[QuotationActivityItem, ...]
    total_items: int


@dataclass(frozen=True, slots=True)
class GetQuotationChangeRequestsQuery:
    quotation_id: uuid.UUID


@dataclass(frozen=True, slots=True)
class QuotationChangeRequestItem:
    change_request_id: uuid.UUID
    quotation_version_id: uuid.UUID
    requested_by_name: str
    requested_by_email: str
    message: str
    status: str
    resolved_by: uuid.UUID | None
    resolved_at: datetime | None
    created_at: datetime


@dataclass(frozen=True, slots=True)
class GetQuotationChangeRequestsResult:
    quotation_id: uuid.UUID
    items: tuple[QuotationChangeRequestItem, ...]
    total_items: int


@dataclass(frozen=True, slots=True)
class ResolveQuotationChangeRequestCommand:
    quotation_id: uuid.UUID
    change_request_id: uuid.UUID
    status: ChangeRequestStatus
    resolved_by: uuid.UUID


@dataclass(frozen=True, slots=True)
class ResolveQuotationChangeRequestResult:
    quotation_id: uuid.UUID
    change_request_id: uuid.UUID
    status: str
    resolved_by: uuid.UUID
    resolved_at: datetime
