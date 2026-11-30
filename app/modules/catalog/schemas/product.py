import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Any, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.core.enums.record_status import RecordStatus
from app.core.pagination.schemas import PaginationMetadata
from app.modules.catalog.enums import ProductMediaRole

CurrencyCode = Annotated[str, Field(pattern=r"^[A-Z]{3}$")]


class ProductAttributeValueOptionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    option_id: uuid.UUID


class ProductAttributeValueInput(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )

    attribute_id: uuid.UUID | None = None
    value: Annotated[str, Field(min_length=1)]
    is_custom: bool = False
    custom_attribute_name: Annotated[
        str | None,
        Field(min_length=1, max_length=150),
    ] = None
    custom_attribute_unit: Annotated[
        str | None,
        Field(min_length=1, max_length=50),
    ] = None
    display_order: int = Field(default=0, ge=0)
    option_id: uuid.UUID | None = None
    selected_options: list[ProductAttributeValueOptionInput] = Field(
        default_factory=list,
        max_length=100,
    )

    @model_validator(mode="after")
    def _validate_value_shape(self) -> Self:
        if self.is_custom:
            if self.attribute_id is not None:
                raise ValueError("custom values must not have attribute_id")
            if self.custom_attribute_name is None:
                raise ValueError("custom values require custom_attribute_name")
            if self.option_id is not None or self.selected_options:
                raise ValueError("custom values cannot use options")
            return self

        if self.attribute_id is None:
            raise ValueError("attribute_id is required for non-custom values")
        if (
            self.custom_attribute_name is not None
            or self.custom_attribute_unit is not None
        ):
            raise ValueError("custom_attribute_* is only allowed for custom values")
        if self.option_id is not None and self.selected_options:
            raise ValueError("use either option_id or selected_options, not both")

        return self


class UpdateProductAttributeValueInput(ProductAttributeValueInput):
    id: uuid.UUID | None = None


class ProductVariantInput(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )

    sku: Annotated[str, Field(min_length=1, max_length=100)]
    name: Annotated[str, Field(min_length=1, max_length=150)]
    variant_type: Annotated[
        str,
        Field(
            min_length=1,
            max_length=50,
            pattern=r"^[a-z0-9]+(_[a-z0-9]+)*$",
        ),
    ]
    variant_value: Annotated[str, Field(min_length=1, max_length=150)]
    additional_price: Decimal = Field(
        default=Decimal("0.00"),
        ge=0,
        max_digits=12,
        decimal_places=2,
    )
    currency: CurrencyCode | None = None
    display_order: int = Field(default=0, ge=0)
    status: RecordStatus = RecordStatus.DRAFT

    @model_validator(mode="after")
    def _validate_price_currency(self) -> Self:
        if self.additional_price > 0 and self.currency is None:
            raise ValueError("currency is required when additional_price is set")
        return self


class ProductMediaInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    media_asset_id: uuid.UUID
    media_role: ProductMediaRole
    display_order: int = Field(default=0, ge=0)


class UpdateProductMediaInput(ProductMediaInput):
    id: uuid.UUID | None = None


class CreateProductRequest(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )

    category_id: uuid.UUID
    product_code: Annotated[str, Field(min_length=1, max_length=100)]
    name: Annotated[str, Field(min_length=1, max_length=150)]
    short_description: Annotated[
        str | None,
        Field(max_length=500),
    ] = None
    description: str | None = None
    starting_price: Decimal | None = Field(
        default=None,
        ge=0,
        max_digits=12,
        decimal_places=2,
    )
    currency: CurrencyCode | None = None
    minimum_order_quantity: int = Field(default=1, gt=0)
    is_featured: bool = False
    display_order: int = Field(default=0, ge=0)
    attribute_values: list[ProductAttributeValueInput] = Field(
        default_factory=list,
        max_length=100,
    )
    variants: list[ProductVariantInput] = Field(
        default_factory=list,
        max_length=200,
    )
    media: list[ProductMediaInput] = Field(
        default_factory=list,
        max_length=50,
    )

    @model_validator(mode="after")
    def _validate_price_currency(self) -> Self:
        if (self.starting_price is None) != (self.currency is None):
            raise ValueError("starting_price and currency must be provided together")
        return self


class CreateProductResponse(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        from_attributes=True,
    )

    product_id: uuid.UUID
    category_id: uuid.UUID
    product_code: str
    name: str
    slug: str
    status: RecordStatus


class UpdateProductVariantInput(ProductVariantInput):
    id: uuid.UUID | None = None


class UpdateProductRequest(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )

    product_code: Annotated[
        str | None,
        Field(min_length=1, max_length=100),
    ] = None
    name: Annotated[
        str | None,
        Field(min_length=1, max_length=150),
    ] = None
    short_description: Annotated[
        str | None,
        Field(max_length=500),
    ] = None
    description: str | None = None
    starting_price: Decimal | None = Field(
        default=None,
        ge=0,
        max_digits=12,
        decimal_places=2,
    )
    currency: CurrencyCode | None = None
    minimum_order_quantity: int | None = Field(default=None, gt=0)
    is_featured: bool | None = None
    display_order: int | None = Field(default=None, ge=0)

    variants: Annotated[
        list[UpdateProductVariantInput] | None,
        Field(max_length=200),
    ] = None

    attribute_values: Annotated[
        list[UpdateProductAttributeValueInput] | None,
        Field(max_length=100),
    ] = None

    media: Annotated[
        list[UpdateProductMediaInput] | None,
        Field(max_length=50),
    ] = None

    @model_validator(mode="before")
    @classmethod
    def _reject_null_for_required_fields(cls, data: Any) -> Any:
        if isinstance(data, dict):
            for field in (
                "product_code",
                "name",
                "minimum_order_quantity",
                "is_featured",
                "display_order",
                "variants",
                "attribute_values",
                "media",
            ):
                if field in data and data[field] is None:
                    raise ValueError(f"{field} cannot be null")
        return data

    @model_validator(mode="after")
    def _validate_not_empty_and_price(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("at least one field must be provided")

        sent = self.model_fields_set
        if {"starting_price", "currency"} <= sent and (
            (self.starting_price is None) != (self.currency is None)
        ):
            raise ValueError("starting_price and currency must be provided together")
        return self


class UpdateProductResponse(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        from_attributes=True,
    )

    product_id: uuid.UUID
    category_id: uuid.UUID
    product_code: str
    name: str
    slug: str
    short_description: str | None
    description: str | None
    starting_price: Decimal | None
    currency: str | None
    minimum_order_quantity: int
    is_featured: bool
    display_order: int
    status: RecordStatus


class ProductListCategoryResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    category_id: uuid.UUID
    name: str
    slug: str


class ProductListImageResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    media_asset_id: uuid.UUID
    url: str


class ProductListItemResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    product_id: uuid.UUID
    product_code: str
    name: str
    slug: str
    status: RecordStatus
    category: ProductListCategoryResponse
    is_featured: bool
    display_order: int
    starting_price: Decimal | None
    currency: str | None
    created_at: datetime
    updated_at: datetime
    primary_image: ProductListImageResponse | None


class ProductListResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    items: list[ProductListItemResponse]
    pagination: PaginationMetadata


class ProductCategorySummaryResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    category_id: uuid.UUID
    name: str
    slug: str


class ProductDetailOptionResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    option_id: uuid.UUID
    label: str
    value: str


class ProductDetailAttributeValueResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    id: uuid.UUID
    attribute_id: uuid.UUID | None
    attribute_name: str | None
    attribute_slug: str | None
    attribute_data_type: str | None
    attribute_unit: str | None
    is_custom: bool
    custom_attribute_name: str | None
    custom_attribute_unit: str | None
    value: str
    display_order: int
    option: ProductDetailOptionResponse | None
    selected_options: list[ProductDetailOptionResponse]


class ProductDetailVariantResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    id: uuid.UUID
    sku: str
    name: str
    variant_type: str
    variant_value: str
    additional_price: Decimal
    currency: str | None
    display_order: int
    status: RecordStatus


class ProductDetailMediaResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    id: uuid.UUID
    media_asset_id: uuid.UUID
    media_role: ProductMediaRole
    display_order: int
    url: str | None


class ProductDetailResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    product_id: uuid.UUID
    category: ProductCategorySummaryResponse
    product_code: str
    name: str
    slug: str
    short_description: str | None
    description: str | None
    starting_price: Decimal | None
    currency: str | None
    minimum_order_quantity: int
    is_featured: bool
    display_order: int
    status: RecordStatus
    published_at: datetime | None
    created_by: uuid.UUID | None
    updated_by: uuid.UUID | None
    created_at: datetime
    updated_at: datetime
    attribute_values: list[ProductDetailAttributeValueResponse]
    variants: list[ProductDetailVariantResponse]
    media: list[ProductDetailMediaResponse]


class ProductLifecycleRequest(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
    )

    product_ids: list[uuid.UUID] = Field(
        min_length=1,
        max_length=100,
    )

    @model_validator(mode="after")
    def _validate_unique_product_ids(self) -> Self:
        if len(self.product_ids) != len(set(self.product_ids)):
            raise ValueError("duplicate product IDs are not allowed")
        return self


class ProductLifecycleItemResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    product_id: uuid.UUID
    success: bool
    status: RecordStatus | None
    error_code: str | None
    error_message: str | None


class ProductLifecycleResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    items: list[ProductLifecycleItemResponse]
