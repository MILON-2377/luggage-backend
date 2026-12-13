import uuid
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.core.rate_limit.dependencies import rate_limit
from app.core.rate_limit.policies import RateLimitPolicyName
from app.modules.catalog.contracts.services.product import AbstractProductService
from app.modules.catalog.dependencies.product import get_product_service
from app.modules.catalog.dtos.product import ListPublicProductsQuery
from app.modules.catalog.enums import PublicProductSort
from app.modules.catalog.schemas.public_product import (
    PublicProductDetailResponse,
    PublicProductListItemResponse,
    PublicProductListResponse,
)

router = APIRouter(prefix="/products")


@router.get(
    "",
    response_model=PublicProductListResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(rate_limit(RateLimitPolicyName.PUBLIC_API))],
)
async def list_public_products(
    response: Response,
    service: Annotated[
        AbstractProductService,
        Depends(get_product_service),
    ],
    limit: Annotated[int, Query(ge=1, le=48)] = 24,
    cursor: Annotated[
        str | None,
        Query(min_length=1, max_length=512),
    ] = None,
    q: Annotated[
        str | None,
        Query(min_length=2, max_length=100, pattern=r"^[^\x00]+$"),
    ] = None,
    category_id: uuid.UUID | None = None,
    include_subcategories: bool = True,
    is_featured: bool | None = None,
    min_price: Annotated[
        Decimal | None,
        Query(ge=0, max_digits=12, decimal_places=2),
    ] = None,
    max_price: Annotated[
        Decimal | None,
        Query(ge=0, max_digits=12, decimal_places=2),
    ] = None,
    currency: Annotated[
        str | None,
        Query(pattern=r"^[A-Z]{3}$"),
    ] = None,
    sort: PublicProductSort = PublicProductSort.FEATURED,
) -> PublicProductListResponse:
    result = await service.list_public_products(
        ListPublicProductsQuery(
            limit=limit,
            cursor=cursor,
            search=q,
            category_id=category_id,
            include_subcategories=include_subcategories,
            is_featured=is_featured,
            min_price=min_price,
            max_price=max_price,
            currency=currency,
            sort=sort,
        )
    )

    response.headers["Cache-Control"] = "public, max-age=60"

    return PublicProductListResponse(
        items=[
            PublicProductListItemResponse.model_validate(item) for item in result.items
        ],
        limit=result.limit,
        has_next=result.has_next,
        next_cursor=result.next_cursor,
    )


@router.get(
    "/{product_id}",
    response_model=PublicProductDetailResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(rate_limit(RateLimitPolicyName.PUBLIC_API))],
)
async def get_public_product(
    product_id: uuid.UUID,
    response: Response,
    service: Annotated[
        AbstractProductService,
        Depends(get_product_service),
    ],
) -> PublicProductDetailResponse:
    result = await service.get_public_product(product_id)

    response.headers["Cache-Control"] = "public, max-age=60"

    return PublicProductDetailResponse.model_validate(result)
