import uuid
from dataclasses import dataclass

from app.modules.catalog.enums import AttributeDataType


@dataclass(frozen=True, slots=True)
class CreateAttributeOptionCommand:
    label: str
    value: str
    display_order: int


@dataclass(frozen=True, slots=True)
class CreateProductAttributeCommand:
    name: str
    description: str | None
    data_type: AttributeDataType
    unit: str | None
    is_custom_allowed: bool
    options: tuple[CreateAttributeOptionCommand, ...]


@dataclass(frozen=True, slots=True)
class ProductAttributeOptionItem:
    option_id: uuid.UUID
    label: str
    value: str
    display_order: int


@dataclass(frozen=True, slots=True)
class CreateProductAttributeResult:
    attribute_id: uuid.UUID
    name: str
    slug: str
    description: str | None
    data_type: AttributeDataType
    unit: str | None
    is_custom_allowed: bool
    options: tuple[ProductAttributeOptionItem, ...]


@dataclass(frozen=True, slots=True)
class ProductAttributeListItem:
    attribute_id: uuid.UUID
    name: str
    slug: str
    description: str | None
    data_type: AttributeDataType
    unit: str | None
    is_custom_allowed: bool


@dataclass(frozen=True, slots=True)
class ListProductAttributesResult:
    items: tuple[ProductAttributeListItem, ...]
    total_items: int


@dataclass(frozen=True, slots=True)
class UpdateAttributeOptionCommand:
    option_id: uuid.UUID | None
    label: str
    value: str
    display_order: int


@dataclass(frozen=True, slots=True)
class UpdateProductAttributeCommand:
    attribute_id: uuid.UUID
    name: str | None
    description: str | None
    data_type: AttributeDataType | None
    unit: str | None
    is_custom_allowed: bool | None
    options: tuple[UpdateAttributeOptionCommand, ...] | None
    provided_fields: frozenset[str]


@dataclass(frozen=True, slots=True)
class UpdateProductAttributeResult:
    attribute_id: uuid.UUID
    name: str
    slug: str
    description: str | None
    data_type: AttributeDataType
    unit: str | None
    is_custom_allowed: bool
    options: tuple[ProductAttributeOptionItem, ...]


@dataclass(frozen=True, slots=True)
class GetProductAttributeResult:
    attribute_id: uuid.UUID
    name: str
    slug: str
    description: str | None
    data_type: AttributeDataType
    unit: str | None
    is_custom_allowed: bool
    options: tuple[ProductAttributeOptionItem, ...]
