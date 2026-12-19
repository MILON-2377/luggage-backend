import uuid

from pydantic import BaseModel, ConfigDict, Field

from app.core.pagination.schemas import PaginatedResponse
from app.modules.catalog.enums import CategoryMediaRole


class PublicProductCategoryMediaResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    media_role: CategoryMediaRole
    url: str


class PublicProductCategoryTreeItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    category_id: uuid.UUID
    name: str
    slug: str
    description: str | None
    media: list[PublicProductCategoryMediaResponse] = Field(default_factory=list)
    children: list["PublicProductCategoryTreeItemResponse"] = Field(
        default_factory=list,
    )


class PublicProductCategoryListResponse(
    PaginatedResponse[PublicProductCategoryTreeItemResponse],
):
    pass
