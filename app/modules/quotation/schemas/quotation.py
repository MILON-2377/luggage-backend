import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from app.core.pagination.schemas import PaginatedResponse


class CreateQuotationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    inquiry_id: uuid.UUID
    valid_until: AwareDatetime | None = None


class CreateQuotationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    quotation_id: uuid.UUID
    inquiry_id: uuid.UUID
    quotation_number: str
    status: str
    valid_until: AwareDatetime | None


class QuotationInquiryResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    inquiry_id: uuid.UUID
    inquiry_number: str
    customer_name: str
    company_name: str | None
    email: str
    phone: str | None
    country: str | None
    subject: str | None
    message: str


class QuotationItemResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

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


class QuotationVersionResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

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
    created_at: AwareDatetime
    items: list[QuotationItemResponse]


class QuotationDetailResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    quotation_id: uuid.UUID
    inquiry: QuotationInquiryResponse
    quotation_number: str
    status: str
    valid_until: AwareDatetime | None
    current_version: QuotationVersionResponse | None
    created_at: AwareDatetime
    updated_at: AwareDatetime


class CreateQuotationVersionItemRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    product_id: uuid.UUID | None = None
    product_variant_id: uuid.UUID | None = None
    product_name: str = Field(min_length=1, max_length=255)
    product_code: str | None = Field(default=None, max_length=100)
    description: str | None = None
    quantity: int = Field(gt=0)
    unit_price: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    discount_amount: Decimal = Field(
        default=Decimal("0.00"),
        ge=0,
        max_digits=12,
        decimal_places=2,
    )
    specifications: dict | None = None

    @field_validator("product_name")
    @classmethod
    def _normalize_product_name(cls, value: str) -> str:
        return value.strip()

    @field_validator("product_code")
    @classmethod
    def _normalize_product_code(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None

    @model_validator(mode="after")
    def _validate_item(self):
        if self.product_variant_id is not None and self.product_id is None:
            raise ValueError(
                "product_id is required when product_variant_id is provided"
            )

        if self.discount_amount > self.quantity * self.unit_price:
            raise ValueError("discount_amount cannot exceed the item subtotal")

        return self


class CreateQuotationVersionRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    discount_amount: Decimal = Field(
        default=Decimal("0.00"),
        ge=0,
        max_digits=12,
        decimal_places=2,
    )
    shipping_cost: Decimal = Field(
        default=Decimal("0.00"),
        ge=0,
        max_digits=12,
        decimal_places=2,
    )
    tax_amount: Decimal = Field(
        default=Decimal("0.00"),
        ge=0,
        max_digits=12,
        decimal_places=2,
    )
    currency: str = Field(min_length=3, max_length=3, pattern=r"^[A-Z]{3}$")
    payment_terms: str | None = None
    delivery_terms: str | None = None
    notes: str | None = None
    items: list[CreateQuotationVersionItemRequest] = Field(min_length=1)

    @field_validator("currency")
    @classmethod
    def _normalize_currency(cls, value: str) -> str:
        return value.strip().upper()


class CreateQuotationVersionResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    quotation_id: uuid.UUID
    version_id: uuid.UUID
    version_number: int
    subtotal: Decimal
    discount_amount: Decimal
    shipping_cost: Decimal
    tax_amount: Decimal
    total_amount: Decimal
    currency: str


class UpdateQuotationVersionRequest(CreateQuotationVersionRequest):
    pass


class UpdateQuotationVersionResponse(CreateQuotationVersionResponse):
    pass


class SendQuotationResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    quotation_id: uuid.UUID
    quotation_number: str
    recipient_email: str
    status: str
    access_url: str
    expires_at: AwareDatetime


class QuotationListItemResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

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


class QuotationListResponse(PaginatedResponse[QuotationListItemResponse]):
    pass
