import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict

from app.modules.catalog.enums import ProductMediaRole


class PublicProductListCategoryResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    category_id: uuid.UUID
    name: str
    slug: str


class PublicProductListImageResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    url: str


class PublicProductListItemResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    product_id: uuid.UUID
    product_code: str
    name: str
    slug: str
    short_description: str | None
    category: PublicProductListCategoryResponse
    is_featured: bool
    starting_price: Decimal | None
    currency: str | None
    primary_image: PublicProductListImageResponse | None


class PublicProductListResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    items: list[PublicProductListItemResponse]
    limit: int
    has_next: bool
    next_cursor: str | None



class PublicProductDetailOptionResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    option_id: uuid.UUID
    label: str
    value: str


class PublicProductDetailAttributeValueResponse(BaseModel):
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
    option: PublicProductDetailOptionResponse | None
    selected_options: list[PublicProductDetailOptionResponse]


class PublicProductDetailVariantResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    id: uuid.UUID
    sku: str
    name: str
    variant_type: str
    variant_value: str
    additional_price: Decimal
    currency: str | None
    display_order: int


class PublicProductDetailMediaResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    id: uuid.UUID
    media_asset_id: uuid.UUID
    media_role: ProductMediaRole
    display_order: int
    url: str


class PublicProductDetailResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    product_id: uuid.UUID
    category: PublicProductListCategoryResponse
    product_code: str
    name: str
    slug: str
    short_description: str | None
    description: str | None
    starting_price: Decimal | None
    currency: str | None
    minimum_order_quantity: int
    is_featured: bool
    published_at: datetime | None
    attribute_values: list[PublicProductDetailAttributeValueResponse]
    variants: list[PublicProductDetailVariantResponse]
    media: list[PublicProductDetailMediaResponse]
