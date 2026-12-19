from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.core.pagination.params import PaginationParams
from app.core.pagination.schemas import PaginationMetadata
from app.core.rate_limit.dependencies import rate_limit
from app.core.rate_limit.policies import RateLimitPolicyName
from app.modules.catalog.contracts.services.product_category import (
    AbstractProductCategoryService,
)
from app.modules.catalog.dependencies.product_category import (
    get_product_category_service,
)
from app.modules.catalog.schemas.public_product_category import (
    PublicProductCategoryListResponse,
    PublicProductCategoryTreeItemResponse,
)

router = APIRouter(prefix="/categories")


@router.get(
    "",
    response_model=PublicProductCategoryListResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(rate_limit(RateLimitPolicyName.PUBLIC_API))],
)
async def list_public_product_categories(
    pagination: Annotated[PaginationParams, Depends()],
    service: Annotated[
        AbstractProductCategoryService,
        Depends(get_product_category_service),
    ],
) -> PublicProductCategoryListResponse:
    result = await service.list_public_categories(
        page=pagination.page,
        page_size=pagination.page_size,
    )

    return PublicProductCategoryListResponse(
        items=[
            PublicProductCategoryTreeItemResponse.model_validate(item)
            for item in result.items
        ],
        pagination=PaginationMetadata(
            page=result.page,
            page_size=result.page_size,
            total_items=result.total_items,
            total_pages=result.total_pages,
            has_previous=result.has_previous,
            has_next=result.has_next,
        ),
    )