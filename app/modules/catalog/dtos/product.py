import uuid
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from app.core.enums.record_status import RecordStatus
from app.core.unset import UNSET, Unset
from app.modules.catalog.enums import (
    ProductMediaRole,
    ProductSortField,
    PublicProductSort,
    SortDirection,
)


@dataclass(frozen=True, slots=True)
class CreateProductAttributeValueOptionCommand:
    option_id: uuid.UUID


@dataclass(frozen=True, slots=True)
class CreateProductAttributeValueCommand:
    attribute_id: uuid.UUID | None
    value: str
    is_custom: bool
    display_order: int
    custom_attribute_name: str | None = None
    custom_attribute_unit: str | None = None
    option_id: uuid.UUID | None = None
    selected_options: tuple[CreateProductAttributeValueOptionCommand, ...] = ()


@dataclass(frozen=True, slots=True)
class CreateProductVariantCommand:
    sku: str
    name: str
    variant_type: str
    variant_value: str
    additional_price: Decimal
    currency: str | None
    display_order: int
    status: RecordStatus


@dataclass(frozen=True, slots=True)
class CreateProductMediaCommand:
    media_asset_id: uuid.UUID
    media_role: ProductMediaRole
    display_order: int


@dataclass(frozen=True, slots=True)
class CreateProductCommand:
    category_id: uuid.UUID
    product_code: str
    name: str
    short_description: str | None
    description: str | None
    starting_price: Decimal | None
    currency: str | None
    minimum_order_quantity: int
    is_featured: bool
    display_order: int
    attribute_values: tuple[CreateProductAttributeValueCommand, ...] = ()
    variants: tuple[CreateProductVariantCommand, ...] = ()
    media: tuple[CreateProductMediaCommand, ...] = ()


@dataclass(frozen=True, slots=True)
class CreateProductResult:
    product_id: uuid.UUID
    category_id: uuid.UUID
    product_code: str
    name: str
    slug: str
    status: RecordStatus


@dataclass(frozen=True, slots=True)
class UpdateProductResult:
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


@dataclass(frozen=True, slots=True)
class UpdateProductVariantCommand:
    sku: str
    name: str
    variant_type: str
    variant_value: str
    additional_price: Decimal
    currency: str | None
    display_order: int
    status: RecordStatus
    id: uuid.UUID | None = None


@dataclass(frozen=True, slots=True)
class UpdateProductAttributeValueCommand:
    attribute_id: uuid.UUID | None
    value: str
    is_custom: bool
    display_order: int
    custom_attribute_name: str | None = None
    custom_attribute_unit: str | None = None
    option_id: uuid.UUID | None = None
    selected_options: tuple[CreateProductAttributeValueOptionCommand, ...] = ()
    id: uuid.UUID | None = None


@dataclass(frozen=True, slots=True)
class UpdateProductMediaCommand:
    media_asset_id: uuid.UUID
    media_role: ProductMediaRole
    display_order: int
    id: uuid.UUID | None = None


@dataclass(frozen=True, slots=True)
class UpdateProductCommand:
    product_id: uuid.UUID
    product_code: str | Unset = UNSET
    name: str | Unset = UNSET
    short_description: str | None | Unset = UNSET
    description: str | None | Unset = UNSET
    starting_price: Decimal | None | Unset = UNSET
    currency: str | None | Unset = UNSET
    minimum_order_quantity: int | Unset = UNSET
    is_featured: bool | Unset = UNSET
    display_order: int | Unset = UNSET
    variants: tuple[UpdateProductVariantCommand, ...] | Unset = UNSET
    attribute_values: tuple[UpdateProductAttributeValueCommand, ...] | Unset = UNSET
    media: tuple[UpdateProductMediaCommand, ...] | Unset = UNSET


@dataclass(frozen=True, slots=True)
class ProductListCategory:
    category_id: uuid.UUID
    name: str
    slug: str


@dataclass(frozen=True, slots=True)
class ProductListImage:
    media_asset_id: uuid.UUID
    url: str


@dataclass(frozen=True, slots=True)
class ProductListItem:
    product_id: uuid.UUID
    product_code: str
    name: str
    slug: str
    status: RecordStatus
    category: ProductListCategory
    is_featured: bool
    display_order: int
    starting_price: Decimal | None
    currency: str | None
    created_at: datetime
    updated_at: datetime
    primary_image: ProductListImage | None = None


@dataclass(frozen=True, slots=True)
class ListProductsResult:
    items: tuple[ProductListItem, ...]
    page: int
    page_size: int
    total_items: int
    total_pages: int
    has_previous: bool
    has_next: bool


@dataclass(frozen=True, slots=True)
class ListProductsQuery:
    page: int
    page_size: int
    search: str | None = None
    status: RecordStatus | None = None
    category_id: uuid.UUID | None = None
    include_subcategories: bool = False
    is_featured: bool | None = None
    sort_by: ProductSortField = ProductSortField.DISPLAY_ORDER
    sort_direction: SortDirection = SortDirection.ASC


@dataclass(frozen=True, slots=True)
class ListPublicProductsQuery:
    limit: int
    cursor: str | None = None
    search: str | None = None
    category_id: uuid.UUID | None = None
    include_subcategories: bool = True
    is_featured: bool | None = None
    min_price: Decimal | None = None
    max_price: Decimal | None = None
    currency: str | None = None
    sort: PublicProductSort = PublicProductSort.FEATURED


@dataclass(frozen=True, slots=True)
class PublicProductListCategory:
    category_id: uuid.UUID
    name: str
    slug: str


@dataclass(frozen=True, slots=True)
class PublicProductListImage:
    url: str


@dataclass(frozen=True, slots=True)
class PublicProductListItem:
    product_id: uuid.UUID
    product_code: str
    name: str
    slug: str
    short_description: str | None
    category: PublicProductListCategory
    is_featured: bool
    starting_price: Decimal | None
    currency: str | None
    primary_image: PublicProductListImage | None = None


@dataclass(frozen=True, slots=True)
class ListPublicProductsResult:
    items: tuple[PublicProductListItem, ...]
    limit: int
    has_next: bool
    next_cursor: str | None = None


# app/modules/catalog/dtos/product.py  (add at the end of the file)
@dataclass(frozen=True, slots=True)
class ProductCategorySummary:
    category_id: uuid.UUID
    name: str
    slug: str


@dataclass(frozen=True, slots=True)
class ProductDetailOptionItem:
    option_id: uuid.UUID
    label: str
    value: str


@dataclass(frozen=True, slots=True)
class ProductDetailAttributeValueItem:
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
    option: ProductDetailOptionItem | None
    selected_options: tuple[ProductDetailOptionItem, ...]


@dataclass(frozen=True, slots=True)
class ProductDetailVariantItem:
    id: uuid.UUID
    sku: str
    name: str
    variant_type: str
    variant_value: str
    additional_price: Decimal
    currency: str | None
    display_order: int
    status: RecordStatus


@dataclass(frozen=True, slots=True)
class ProductDetailMediaItem:
    id: uuid.UUID
    media_asset_id: uuid.UUID
    media_role: ProductMediaRole
    display_order: int
    url: str | None


@dataclass(frozen=True, slots=True)
class ProductDetailResult:
    product_id: uuid.UUID
    category: ProductCategorySummary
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
    attribute_values: tuple[ProductDetailAttributeValueItem, ...]
    variants: tuple[ProductDetailVariantItem, ...]
    media: tuple[ProductDetailMediaItem, ...]


@dataclass(frozen=True, slots=True)
class ProductLifecycleCommand:
    product_ids: tuple[uuid.UUID, ...]
    updated_by: uuid.UUID | None = None


@dataclass(frozen=True, slots=True)
class ProductLifecycleItemResult:
    product_id: uuid.UUID
    success: bool
    status: RecordStatus | None = None
    error_code: str | None = None
    error_message: str | None = None


# app/modules/catalog/dtos/product.py  (add at the end of the file)


@dataclass(frozen=True, slots=True)
class PublicProductDetailOption:
    option_id: uuid.UUID
    label: str
    value: str


@dataclass(frozen=True, slots=True)
class PublicProductDetailAttributeValue:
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
    option: PublicProductDetailOption | None
    selected_options: tuple[PublicProductDetailOption, ...]


@dataclass(frozen=True, slots=True)
class PublicProductDetailVariant:
    id: uuid.UUID
    sku: str
    name: str
    variant_type: str
    variant_value: str
    additional_price: Decimal
    currency: str | None
    display_order: int


@dataclass(frozen=True, slots=True)
class PublicProductDetailMedia:
    id: uuid.UUID
    media_asset_id: uuid.UUID
    media_role: ProductMediaRole
    display_order: int
    url: str


@dataclass(frozen=True, slots=True)
class PublicProductDetailResult:
    product_id: uuid.UUID
    category: PublicProductListCategory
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
    attribute_values: tuple[PublicProductDetailAttributeValue, ...]
    variants: tuple[PublicProductDetailVariant, ...]
    media: tuple[PublicProductDetailMedia, ...]
