import uuid
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from ipaddress import IPv4Address, IPv6Address


@dataclass(frozen=True, slots=True)
class GetPublicQuotationQuery:
    token: str


@dataclass(frozen=True, slots=True)
class PublicQuotationItem:
    product_name: str
    product_code: str | None
    description: str | None
    quantity: int
    unit_price: Decimal
    discount_amount: Decimal
    total_price: Decimal
    specifications: dict | None


@dataclass(frozen=True, slots=True)
class PublicQuotationVersion:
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
    items: tuple[PublicQuotationItem, ...]


@dataclass(frozen=True, slots=True)
class GetPublicQuotationResult:
    quotation_id: uuid.UUID
    quotation_number: str
    status: str
    valid_until: datetime | None
    current_version: PublicQuotationVersion


@dataclass(frozen=True, slots=True)
class GetPublicQuotationPDFQuery:
    token: str


@dataclass(frozen=True, slots=True)
class AcceptPublicQuotationCommand:
    token: str
    accepted_by_name: str
    accepted_by_email: str
    ip_address: IPv4Address | IPv6Address | None
    user_agent: str | None


@dataclass(frozen=True, slots=True)
class AcceptPublicQuotationResult:
    quotation_id: uuid.UUID
    quotation_number: str
    status: str
    accepted_at: datetime


@dataclass(frozen=True, slots=True)
class RejectPublicQuotationCommand:
    token: str
    rejected_by_name: str
    rejected_by_email: str
    reason: str | None
    ip_address: IPv4Address | IPv6Address | None
    user_agent: str | None


@dataclass(frozen=True, slots=True)
class RejectPublicQuotationResult:
    quotation_id: uuid.UUID
    quotation_number: str
    status: str
    rejection_id: uuid.UUID
    quotation_version_id: uuid.UUID
    rejected_by_name: str
    rejected_by_email: str
    reason: str | None
    rejected_at: datetime



@dataclass(frozen=True, slots=True)
class CreatePublicQuotationChangeRequestCommand:
    token: str
    requested_by_name: str
    requested_by_email: str
    message: str
    ip_address: IPv4Address | IPv6Address | None
    user_agent: str | None


@dataclass(frozen=True, slots=True)
class CreatePublicQuotationChangeRequestResult:
    change_request_id: uuid.UUID
    quotation_id: uuid.UUID
    quotation_number: str
    quotation_version_id: uuid.UUID
    requested_by_name: str
    requested_by_email: str
    message: str
    status: str
    created_at: datetime