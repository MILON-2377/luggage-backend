import uuid
from dataclasses import dataclass
from decimal import Decimal

from app.core.enums.record_status import RecordStatus
from app.core.unset import UNSET, Unset
from app.modules.catalog.enums import ProductMediaRole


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