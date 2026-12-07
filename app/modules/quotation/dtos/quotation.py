import uuid
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Literal

from app.modules.quotation.enums import QuotationStatus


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
