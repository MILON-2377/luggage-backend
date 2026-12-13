import uuid
from decimal import Decimal

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    field_validator,
)


class PublicQuotationItemResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    product_name: str
    product_code: str | None
    description: str | None
    quantity: int
    unit_price: Decimal
    discount_amount: Decimal
    total_price: Decimal
    specifications: dict | None


class PublicQuotationVersionResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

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
    items: list[PublicQuotationItemResponse]


class PublicQuotationResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    quotation_id: uuid.UUID
    quotation_number: str
    status: str
    valid_until: AwareDatetime | None
    current_version: PublicQuotationVersionResponse


class AcceptPublicQuotationRequest(BaseModel):
    model_config = ConfigDict(frozen=True)

    accepted_by_name: str = Field(min_length=1, max_length=255)
    accepted_by_email: EmailStr

    @field_validator("accepted_by_name", mode="before")
    @classmethod
    def strip_accepted_by_name(cls, value: str) -> str:
        if isinstance(value, str):
            return value.strip()
        return value


class AcceptPublicQuotationResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    quotation_id: uuid.UUID
    quotation_number: str
    status: str
    accepted_at: AwareDatetime


class RejectPublicQuotationRequest(BaseModel):
    model_config = ConfigDict(frozen=True)

    rejected_by_name: str = Field(min_length=1, max_length=255)
    rejected_by_email: EmailStr
    reason: str | None = Field(default=None, max_length=5000)

    @field_validator("rejected_by_name", mode="before")
    @classmethod
    def strip_rejected_by_name(cls, value: str) -> str:
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("reason", mode="before")
    @classmethod
    def strip_reason(cls, value: str | None) -> str | None:
        if isinstance(value, str):
            return value.strip() or None
        return value


class RejectPublicQuotationResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    quotation_id: uuid.UUID
    quotation_number: str
    status: str
    rejected_at: AwareDatetime


class CreatePublicQuotationChangeRequestRequest(BaseModel):
    model_config = ConfigDict(frozen=True)

    requested_by_name: str = Field(min_length=1, max_length=255)
    requested_by_email: EmailStr
    message: str = Field(min_length=1, max_length=10000)

    @field_validator("requested_by_name", mode="before")
    @classmethod
    def strip_requested_by_name(cls, value: str) -> str:
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("message", mode="before")
    @classmethod
    def strip_message(cls, value: str) -> str:
        if isinstance(value, str):
            return value.strip()
        return value


class CreatePublicQuotationChangeRequestResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    change_request_id: uuid.UUID
    quotation_id: uuid.UUID
    quotation_number: str
    quotation_version_id: uuid.UUID
    requested_by_name: str
    requested_by_email: EmailStr
    message: str
    status: str
    created_at: AwareDatetime
