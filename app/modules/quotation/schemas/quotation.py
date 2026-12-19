import uuid
from datetime import UTC, datetime
from decimal import Decimal

from pydantic import (
    AliasChoices,
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from app.core.pagination.schemas import PaginatedResponse
from app.modules.quotation.enums import (
    AcceptanceMethod,
    ChangeRequestStatus,
    Currency,
    QuotationStatus,
    RejectionMethod,
)

MAX_TEXT_LENGTH = 5000
MAX_TERMS_LENGTH = 2000
MAX_ITEMS_PER_VERSION = 200


def _ensure_future(value: datetime | None) -> datetime | None:
    if value is not None and value <= datetime.now(UTC):
        raise ValueError("valid_until must be in the future")
    return value


class CreateQuotationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    inquiry_id: uuid.UUID
    valid_until: AwareDatetime | None = None


class CreateQuotationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    quotation_id: uuid.UUID
    inquiry_id: uuid.UUID
    quotation_number: str
    status: QuotationStatus
    valid_until: AwareDatetime | None


class DuplicateQuotationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    valid_until: AwareDatetime | None = None


class DuplicateQuotationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    quotation_id: uuid.UUID
    source_quotation_id: uuid.UUID
    inquiry_id: uuid.UUID
    quotation_number: str
    status: QuotationStatus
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
    status: QuotationStatus
    valid_until: AwareDatetime | None
    current_version: QuotationVersionResponse | None
    created_at: AwareDatetime
    updated_at: AwareDatetime


class CreateQuotationVersionItemRequest(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        str_strip_whitespace=True,  # new
    )

    product_id: uuid.UUID | None = None
    product_variant_id: uuid.UUID | None = None
    product_name: str = Field(min_length=1, max_length=255)
    product_code: str | None = Field(default=None, max_length=100)
    description: str | None = Field(default=None, max_length=MAX_TEXT_LENGTH)
    quantity: int = Field(gt=0)
    unit_price: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    discount_amount: Decimal = Field(
        default=Decimal("0.00"),
        ge=0,
        max_digits=12,
        decimal_places=2,
    )
    specifications: dict | None = None

    @field_validator("product_code")
    @classmethod
    def _normalize_product_code(cls, value: str | None) -> str | None:
        return value or None

    @model_validator(mode="after")
    def _validate_item(self):
        if self.product_variant_id is not None and self.product_id is None:
            raise ValueError(
                "product_id is required when product_variant_id is provided"
            )

        if self.discount_amount > self.item_subtotal:
            raise ValueError("discount_amount cannot exceed the item subtotal")

        return self

    @property
    def item_subtotal(self) -> Decimal:
        return self.quantity * self.unit_price


class CreateQuotationVersionRequest(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        str_strip_whitespace=True,
    )

    currency: Currency = Currency.USD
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

    payment_terms: str | None = Field(default=None, max_length=MAX_TERMS_LENGTH)
    delivery_terms: str | None = Field(default=None, max_length=MAX_TERMS_LENGTH)
    notes: str | None = Field(default=None, max_length=MAX_TEXT_LENGTH)
    items: list[CreateQuotationVersionItemRequest] = Field(
        min_length=1,
        max_length=MAX_ITEMS_PER_VERSION,
    )

    @field_validator("currency", mode="before")
    @classmethod
    def _normalize_currency(cls, value):
        return value.strip().upper() if isinstance(value, str) else value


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


class SetCurrentQuotationVersionResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    quotation_id: uuid.UUID
    version_id: uuid.UUID
    version_number: int
    previous_version_id: uuid.UUID | None


class SendQuotationResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    quotation_id: uuid.UUID
    quotation_number: str
    recipient_email: str
    status: QuotationStatus
    access_url: str
    expires_at: AwareDatetime


class QuotationListItemResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    quotation_id: uuid.UUID
    quotation_number: str
    status: QuotationStatus
    inquiry_id: uuid.UUID
    inquiry_number: str
    customer_name: str
    company_name: str | None
    valid_until: AwareDatetime | None
    current_version_number: int | None
    currency: str | None
    total_amount: Decimal | None
    created_at: AwareDatetime
    updated_at: AwareDatetime
    deleted_at: AwareDatetime | None


class QuotationListResponse(PaginatedResponse[QuotationListItemResponse]):
    pass


class QuotationStatsResponse(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        from_attributes=True,
    )

    total_quotations: int
    draft_count: int
    sent_count: int
    accepted_count: int
    rejected_count: int
    expired_count: int
    cancelled_count: int
    expiring_within_7_days: int


class UpdateQuotationRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    valid_until: AwareDatetime


class UpdateQuotationResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    quotation_id: uuid.UUID
    valid_until: AwareDatetime


class RestoreQuotationResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)
    quotation_id: uuid.UUID
    restored_at: AwareDatetime


class InquiryQuotationListItemResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)
    quotation_id: uuid.UUID
    quotation_number: str
    status: QuotationStatus
    valid_until: AwareDatetime | None
    current_version_number: int | None
    currency: str | None
    total_amount: Decimal | None
    created_at: AwareDatetime
    updated_at: AwareDatetime


class GetInquiryQuotationsResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)
    inquiry_id: uuid.UUID
    items: list[InquiryQuotationListItemResponse]
    total_items: int


class GetQuotationVersionsResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)
    quotation_id: uuid.UUID
    versions: list[QuotationVersionResponse]
    total_items: int


class GetQuotationVersionResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    quotation_id: uuid.UUID
    version: QuotationVersionResponse


class ExtendQuotationValidityRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)

    valid_until: AwareDatetime


class ExtendQuotationValidityResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    quotation_id: uuid.UUID
    quotation_number: str
    status: QuotationStatus
    previous_valid_until: AwareDatetime | None
    valid_until: AwareDatetime


class CancelQuotationRequest(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )

    reason: str | None = Field(default=None, min_length=1, max_length=1000)


class CancelQuotationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    quotation_id: uuid.UUID
    quotation_number: str
    status: QuotationStatus
    previous_status: str


class AcceptQuotationRequest(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        str_strip_whitespace=True,
    )

    accepted_by_name: str = Field(min_length=1, max_length=255)
    accepted_by_email: str = Field(
        min_length=3,
        max_length=255,
        pattern=r"^[^@\s]+@[^@\s]+$",
    )
    acceptance_method: AcceptanceMethod

    @field_validator("accepted_by_email")
    @classmethod
    def _normalize_email(cls, value: str) -> str:
        return value.lower()


class AcceptQuotationResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    quotation_id: uuid.UUID
    quotation_number: str
    status: QuotationStatus
    acceptance_id: uuid.UUID
    quotation_version_id: uuid.UUID
    accepted_by_name: str
    accepted_by_email: str
    acceptance_method: AcceptanceMethod
    accepted_at: AwareDatetime


class RejectQuotationRequest(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        str_strip_whitespace=True,
    )

    rejected_by_name: str = Field(min_length=1, max_length=255)
    rejected_by_email: str = Field(
        min_length=3,
        max_length=255,
        pattern=r"^[^@\s]+@[^@\s]+$",
    )
    rejection_method: RejectionMethod
    reason: str | None = Field(default=None, min_length=1, max_length=MAX_TEXT_LENGTH)

    @field_validator("rejected_by_email")
    @classmethod
    def _normalize_email(cls, value: str) -> str:
        return value.lower()


class RejectQuotationResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    quotation_id: uuid.UUID
    quotation_number: str
    status: QuotationStatus
    rejection_id: uuid.UUID
    quotation_version_id: uuid.UUID
    rejected_by_name: str
    rejected_by_email: str
    rejection_method: RejectionMethod
    reason: str | None
    rejected_at: AwareDatetime


class QuotationAccessTokenItemResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    token_id: uuid.UUID
    expires_at: AwareDatetime
    last_accessed_at: AwareDatetime | None
    revoked_at: AwareDatetime | None
    created_at: AwareDatetime


class GetQuotationAccessTokensResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    quotation_id: uuid.UUID
    items: list[QuotationAccessTokenItemResponse]
    total_items: int


class CreateQuotationAccessTokenResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    quotation_id: uuid.UUID
    token_id: uuid.UUID
    access_token: str
    expires_at: AwareDatetime
    created_at: AwareDatetime


class QuotationActivityItemResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    activity_id: uuid.UUID
    action: str
    actor_type: str
    actor_admin_id: uuid.UUID | None
    metadata: dict | None = Field(
        default=None,
        validation_alias=AliasChoices("metadata_", "metadata"),
    )
    created_at: AwareDatetime


class GetQuotationActivitiesResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    quotation_id: uuid.UUID
    items: list[QuotationActivityItemResponse]
    total_items: int


class QuotationChangeRequestItemResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    change_request_id: uuid.UUID
    quotation_version_id: uuid.UUID
    requested_by_name: str
    requested_by_email: str
    message: str
    status: ChangeRequestStatus
    resolved_by: uuid.UUID | None
    resolved_at: AwareDatetime | None
    created_at: AwareDatetime


class GetQuotationChangeRequestsResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    quotation_id: uuid.UUID
    items: list[QuotationChangeRequestItemResponse]
    total_items: int


class ResolveQuotationChangeRequestRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    status: ChangeRequestStatus

    @field_validator("status")
    @classmethod
    def _validate_status(cls, value: ChangeRequestStatus) -> ChangeRequestStatus:
        if value == ChangeRequestStatus.OPEN:
            raise ValueError("status must be 'resolved' or 'dismissed'")
        return value


class ResolveQuotationChangeRequestResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    quotation_id: uuid.UUID
    change_request_id: uuid.UUID
    status: ChangeRequestStatus
    resolved_by: uuid.UUID
    resolved_at: AwareDatetime
