import uuid

from pydantic import BaseModel, ConfigDict, Field

from app.core.pagination.schemas import PaginationMetadata
from app.modules.catalog.enums import AttributeDataType


class ProductAttributeOptionInput(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )

    label: str = Field(min_length=1, max_length=150)
    value: str = Field(min_length=1, max_length=150)
    display_order: int = Field(default=0, ge=0)


class CreateProductAttributeRequest(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )

    name: str = Field(min_length=1, max_length=150)
    description: str | None = None
    data_type: AttributeDataType
    unit: str | None = Field(default=None, max_length=50)
    is_custom_allowed: bool = False
    options: list[ProductAttributeOptionInput] = Field(default_factory=list)


class ProductAttributeOptionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    option_id: uuid.UUID
    label: str
    value: str
    display_order: int


class ProductAttributeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    attribute_id: uuid.UUID
    name: str
    slug: str
    description: str | None
    data_type: AttributeDataType
    unit: str | None
    is_custom_allowed: bool
    options: list[ProductAttributeOptionResponse] = Field(default_factory=list)


class ProductAttributeListItemResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    attribute_id: uuid.UUID
    name: str
    slug: str
    description: str | None
    data_type: AttributeDataType
    unit: str | None
    is_custom_allowed: bool


class ProductAttributeListResponse(BaseModel):
    items: list[ProductAttributeListItemResponse]
    pagination: PaginationMetadata


class UpdateProductAttributeOptionInput(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )

    option_id: uuid.UUID | None = None
    label: str = Field(min_length=1, max_length=150)
    value: str = Field(min_length=1, max_length=150)
    display_order: int = Field(default=0, ge=0)


class UpdateProductAttributeRequest(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )

    name: str | None = Field(default=None, min_length=1, max_length=150)
    description: str | None = None
    data_type: AttributeDataType | None = None
    unit: str | None = Field(default=None, max_length=50)
    is_custom_allowed: bool | None = None
    options: list[UpdateProductAttributeOptionInput] | None = None
