import json
import uuid
from decimal import Decimal
from typing import Annotated, Any, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.modules.inquiry.enums import InquirySource

MAX_ITEMS = 50
MAX_ATTACHMENTS = 10
MAX_SPECIFICATION_KEYS = 20
MAX_SPECIFICATIONS_BYTES = 4096

EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+$"

PUBLIC_INQUIRY_SOURCES = frozenset(
    {
        InquirySource.CONTACT_FORM,
        InquirySource.PRODUCT_PAGE,
    }
)


class CreatePublicInquiryItemRequest(BaseModel):
    product_id: uuid.UUID | None = None
    product_variant_id: uuid.UUID | None = None
    product_name: Annotated[str | None, Field(min_length=1, max_length=255)] = None
    quantity: Annotated[int, Field(ge=1, le=1_000_000)] = 1
    target_price: Annotated[
        Decimal | None,
        Field(ge=0, max_digits=12, decimal_places=2),
    ] = None
    currency: Annotated[str | None, Field(pattern=r"^[A-Z]{3}$")] = None
    specifications: dict[str, Any] | None = None

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )

    @field_validator("specifications")
    @classmethod
    def _limit_specifications(
        cls,
        value: dict[str, Any] | None,
    ) -> dict[str, Any] | None:
        if value is None:
            return None

        if len(value) > MAX_SPECIFICATION_KEYS:
            raise ValueError(
                f"specifications can have at most {MAX_SPECIFICATION_KEYS} keys."
            )

        if len(json.dumps(value, default=str)) > MAX_SPECIFICATIONS_BYTES:
            raise ValueError("specifications is too large.")

        return value

    @model_validator(mode="after")
    def _validate_item(self) -> Self:
        if self.product_variant_id is not None and self.product_id is None:
            raise ValueError("product_variant_id requires product_id.")

        if self.target_price is not None and self.currency is None:
            raise ValueError("currency is required when target_price is provided.")

        if self.product_id is None and not self.product_name:
            raise ValueError(
                "product_name is required when product_id is not provided."
            )

        return self


class CreatePublicInquiryRequest(BaseModel):
    customer_name: Annotated[str, Field(min_length=1, max_length=255)]
    company_name: Annotated[str | None, Field(max_length=255)] = None
    email: Annotated[str, Field(min_length=3, max_length=255, pattern=EMAIL_PATTERN)]
    phone: Annotated[str | None, Field(max_length=50)] = None
    country: Annotated[str | None, Field(max_length=100)] = None
    subject: Annotated[str | None, Field(max_length=255)] = None
    message: Annotated[str, Field(min_length=1, max_length=5000)]
    source: InquirySource = InquirySource.CONTACT_FORM
    items: list[CreatePublicInquiryItemRequest] = Field(
        default_factory=list,
        max_length=MAX_ITEMS,
    )
    attachment_ids: list[uuid.UUID] = Field(
        default_factory=list,
        max_length=MAX_ATTACHMENTS,
    )
    website: Annotated[str | None, Field(max_length=255)] = None

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )

    @field_validator("source")
    @classmethod
    def _validate_source(cls, value: InquirySource) -> InquirySource:
        if value not in PUBLIC_INQUIRY_SOURCES:
            raise ValueError("source is not allowed for public inquiries.")
        return value


class CreatePublicInquiryResponse(BaseModel):
    inquiry_id: uuid.UUID
    inquiry_number: str

    model_config = ConfigDict(frozen=True, from_attributes=True)
