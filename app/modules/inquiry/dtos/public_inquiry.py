import uuid
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from app.modules.inquiry.enums import InquirySource


@dataclass(frozen=True, slots=True)
class CreatePublicInquiryItemCommand:
    product_id: uuid.UUID | None
    product_variant_id: uuid.UUID | None
    product_name: str | None
    quantity: int
    target_price: Decimal | None
    currency: str | None
    specifications: dict[str, Any] | None


@dataclass(frozen=True, slots=True)
class CreatePublicInquiryCommand:
    customer_name: str
    company_name: str | None
    email: str
    phone: str | None
    country: str | None
    subject: str | None
    message: str
    source: InquirySource
    items: tuple[CreatePublicInquiryItemCommand, ...]
    attachment_ids: tuple[uuid.UUID, ...]
    ip_address: str | None
    user_agent: str | None


@dataclass(frozen=True, slots=True)
class CreatePublicInquiryResult:
    inquiry_id: uuid.UUID
    inquiry_number: str
