import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.core.contracts.database.unit_of_work import AbstractUnitOfWork
from app.core.database.dependencies import get_uow
from app.core.enums.record_status import RecordStatus
from app.core.pagination.params import PaginationParams
from app.core.pagination.schemas import PaginationMetadata
from app.core.rate_limit.dependencies import rate_limit
from app.core.rate_limit.policies import RateLimitPolicyName
from app.core.unset import UNSET
from app.modules.authentication.dependencies.current_admin import CurrentAdmin
from app.modules.catalog.contracts.services.product import AbstractProductService
from app.modules.catalog.dependencies.product import get_product_service
from app.modules.catalog.dtos.product import (
    CreateProductAttributeValueCommand,
    CreateProductAttributeValueOptionCommand,
    CreateProductCommand,
    CreateProductMediaCommand,
    CreateProductVariantCommand,
    ListProductsQuery,
    ProductLifecycleCommand,
    UpdateProductAttributeValueCommand,
    UpdateProductCommand,
    UpdateProductMediaCommand,
    UpdateProductVariantCommand,
)
from app.modules.catalog.enums import ProductSortField, SortDirection
from app.modules.catalog.schemas.product import (
    CreateProductRequest,
    CreateProductResponse,
    ProductDetailResponse,
    ProductLifecycleItemResponse,
    ProductLifecycleRequest,
    ProductLifecycleResponse,
    ProductListItemResponse,
    ProductListResponse,
    UpdateProductRequest,
    UpdateProductResponse,
)

router = APIRouter(prefix="/products")


@router.get(
    "",
    response_model=ProductListResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[
        Depends(rate_limit(RateLimitPolicyName.AUTHENTICATED_API)),
    ],
)
async def list_products(
    pagination: Annotated[PaginationParams, Depends()],
    response: Response,
    _admin: CurrentAdmin,
    service: Annotated[
        AbstractProductService,
        Depends(get_product_service),
    ],
    search: Annotated[
        str | None,
        Query(min_length=1, max_length=150),
    ] = None,
    product_status: Annotated[
        RecordStatus | None,
        Query(alias="status"),
    ] = None,
    category_id: uuid.UUID | None = None,
    include_subcategories: bool = False,
    is_featured: bool | None = None,
    sort_by: ProductSortField = ProductSortField.DISPLAY_ORDER,
    sort_direction: SortDirection = SortDirection.ASC,
) -> ProductListResponse:
    result = await service.list_products(
        ListProductsQuery(
            page=pagination.page,
            page_size=pagination.page_size,
            search=search,
            status=product_status,
            category_id=category_id,
            include_subcategories=include_subcategories,
            is_featured=is_featured,
            sort_by=sort_by,
            sort_direction=sort_direction,
        )
    )

    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"

    return ProductListResponse(
        items=[ProductListItemResponse.model_validate(item) for item in result.items],
        pagination=PaginationMetadata(
            page=result.page,
            page_size=result.page_size,
            total_items=result.total_items,
            total_pages=result.total_pages,
            has_previous=result.has_previous,
            has_next=result.has_next,
        ),
    )


@router.get(
    "/{product_id}",
    response_model=ProductDetailResponse,
    dependencies=[
        Depends(rate_limit(RateLimitPolicyName.AUTHENTICATED_API)),
    ],
)
async def get_product(
    product_id: uuid.UUID,
    response: Response,
    _admin: CurrentAdmin,
    service: Annotated[
        AbstractProductService,
        Depends(get_product_service),
    ],
) -> ProductDetailResponse:
    result = await service.get_by_id(product_id)

    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"

    return ProductDetailResponse.model_validate(result)


@router.post(
    "",
    response_model=CreateProductResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[
        Depends(rate_limit(RateLimitPolicyName.AUTHENTICATED_API)),
    ],
)
async def create_product(
    payload: CreateProductRequest,
    response: Response,
    admin: CurrentAdmin,
    service: Annotated[
        AbstractProductService,
        Depends(get_product_service),
    ],
    uow: Annotated[
        AbstractUnitOfWork,
        Depends(get_uow),
    ],
) -> CreateProductResponse:
    command = CreateProductCommand(
        category_id=payload.category_id,
        product_code=payload.product_code,
        name=payload.name,
        short_description=payload.short_description,
        description=payload.description,
        starting_price=payload.starting_price,
        currency=payload.currency,
        minimum_order_quantity=payload.minimum_order_quantity,
        is_featured=payload.is_featured,
        display_order=payload.display_order,
        attribute_values=tuple(
            CreateProductAttributeValueCommand(
                attribute_id=item.attribute_id,
                value=item.value,
                is_custom=item.is_custom,
                custom_attribute_name=item.custom_attribute_name,
                custom_attribute_unit=item.custom_attribute_unit,
                display_order=item.display_order,
                option_id=item.option_id,
                selected_options=tuple(
                    CreateProductAttributeValueOptionCommand(
                        option_id=selected.option_id,
                    )
                    for selected in item.selected_options
                ),
            )
            for item in payload.attribute_values
        ),
        variants=tuple(
            CreateProductVariantCommand(
                sku=item.sku,
                name=item.name,
                variant_type=item.variant_type,
                variant_value=item.variant_value,
                additional_price=item.additional_price,
                currency=item.currency,
                display_order=item.display_order,
                status=item.status,
            )
            for item in payload.variants
        ),
        media=tuple(
            CreateProductMediaCommand(
                media_asset_id=item.media_asset_id,
                media_role=item.media_role,
                display_order=item.display_order,
            )
            for item in payload.media
        ),
    )

    result = await service.create(command, created_by=admin.id)

    await uow.commit()

    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"

    return CreateProductResponse.model_validate(result)


@router.patch(
    "/{product_id}",
    response_model=UpdateProductResponse,
    dependencies=[
        Depends(rate_limit(RateLimitPolicyName.AUTHENTICATED_API)),
    ],
)
async def update_product(
    product_id: uuid.UUID,
    payload: UpdateProductRequest,
    response: Response,
    admin: CurrentAdmin,
    service: Annotated[
        AbstractProductService,
        Depends(get_product_service),
    ],
    uow: Annotated[
        AbstractUnitOfWork,
        Depends(get_uow),
    ],
) -> UpdateProductResponse:
    sent = payload.model_fields_set

    fields = {
        field: getattr(payload, field) if field in sent else UNSET
        for field in (
            "product_code",
            "name",
            "short_description",
            "description",
            "starting_price",
            "currency",
            "minimum_order_quantity",
            "is_featured",
            "display_order",
        )
    }

    variants = UNSET
    if "variants" in sent and payload.variants is not None:
        variants = tuple(
            UpdateProductVariantCommand(
                id=item.id,
                sku=item.sku,
                name=item.name,
                variant_type=item.variant_type,
                variant_value=item.variant_value,
                additional_price=item.additional_price,
                currency=item.currency,
                display_order=item.display_order,
                status=item.status,
            )
            for item in payload.variants
        )

    attribute_values = UNSET
    if "attribute_values" in sent and payload.attribute_values is not None:
        attribute_values = tuple(
            UpdateProductAttributeValueCommand(
                id=item.id,
                attribute_id=item.attribute_id,
                value=item.value,
                is_custom=item.is_custom,
                display_order=item.display_order,
                custom_attribute_name=item.custom_attribute_name,
                custom_attribute_unit=item.custom_attribute_unit,
                option_id=item.option_id,
                selected_options=tuple(
                    CreateProductAttributeValueOptionCommand(
                        option_id=selected.option_id,
                    )
                    for selected in item.selected_options
                ),
            )
            for item in payload.attribute_values
        )

    media = UNSET
    if "media" in sent and payload.media is not None:
        media = tuple(
            UpdateProductMediaCommand(
                id=item.id,
                media_asset_id=item.media_asset_id,
                media_role=item.media_role,
                display_order=item.display_order,
            )
            for item in payload.media
        )

    command = UpdateProductCommand(
        product_id=product_id,
        variants=variants,
        attribute_values=attribute_values,
        media=media,
        **fields,
    )

    result = await service.update(command, updated_by=admin.id)

    await uow.commit()

    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"

    return UpdateProductResponse.model_validate(result)

@router.post(
    "/publish",
    response_model=ProductLifecycleResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[
        Depends(rate_limit(RateLimitPolicyName.AUTHENTICATED_API)),
    ],
)
async def publish_products(
    payload: ProductLifecycleRequest,
    response: Response,
    admin: CurrentAdmin,
    service: Annotated[
        AbstractProductService,
        Depends(get_product_service),
    ],
    uow: Annotated[
        AbstractUnitOfWork,
        Depends(get_uow),
    ],
) -> ProductLifecycleResponse:
    result = await service.bulk_publish(
        ProductLifecycleCommand(
            product_ids=tuple(payload.product_ids),
            updated_by=admin.id,
        )
    )

    await uow.commit()

    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"

    return ProductLifecycleResponse(
        items=[
            ProductLifecycleItemResponse.model_validate(item)
            for item in result
        ]
    )


@router.post(
    "/unpublish",
    response_model=ProductLifecycleResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[
        Depends(rate_limit(RateLimitPolicyName.AUTHENTICATED_API)),
    ],
)
async def unpublish_products(
    payload: ProductLifecycleRequest,
    response: Response,
    admin: CurrentAdmin,
    service: Annotated[
        AbstractProductService,
        Depends(get_product_service),
    ],
    uow: Annotated[
        AbstractUnitOfWork,
        Depends(get_uow),
    ],
) -> ProductLifecycleResponse:
    result = await service.bulk_unpublish(
        ProductLifecycleCommand(
            product_ids=tuple(payload.product_ids),
            updated_by=admin.id,
        )
    )

    await uow.commit()

    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"

    return ProductLifecycleResponse(
        items=[
            ProductLifecycleItemResponse.model_validate(item)
            for item in result
        ]
    )


@router.post(
    "/archive",
    response_model=ProductLifecycleResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[
        Depends(rate_limit(RateLimitPolicyName.AUTHENTICATED_API)),
    ],
)
async def archive_products(
    payload: ProductLifecycleRequest,
    response: Response,
    admin: CurrentAdmin,
    service: Annotated[
        AbstractProductService,
        Depends(get_product_service),
    ],
    uow: Annotated[
        AbstractUnitOfWork,
        Depends(get_uow),
    ],
) -> ProductLifecycleResponse:
    result = await service.bulk_archive(
        ProductLifecycleCommand(
            product_ids=tuple(payload.product_ids),
            updated_by=admin.id,
        )
    )

    await uow.commit()

    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"

    return ProductLifecycleResponse(
        items=[
            ProductLifecycleItemResponse.model_validate(item)
            for item in result
        ]
    )


@router.post(
    "/restore",
    response_model=ProductLifecycleResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[
        Depends(rate_limit(RateLimitPolicyName.AUTHENTICATED_API)),
    ],
)
async def restore_products(
    payload: ProductLifecycleRequest,
    response: Response,
    admin: CurrentAdmin,
    service: Annotated[
        AbstractProductService,
        Depends(get_product_service),
    ],
    uow: Annotated[
        AbstractUnitOfWork,
        Depends(get_uow),
    ],
) -> ProductLifecycleResponse:
    result = await service.bulk_restore(
        ProductLifecycleCommand(
            product_ids=tuple(payload.product_ids),
            updated_by=admin.id,
        )
    )

    await uow.commit()

    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"

    return ProductLifecycleResponse(
        items=[
            ProductLifecycleItemResponse.model_validate(item)
            for item in result
        ]
    )