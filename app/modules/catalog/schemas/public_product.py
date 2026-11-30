import uuid
from decimal import Decimal

from pydantic import BaseModel, ConfigDict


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
