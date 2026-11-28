import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.core.contracts.database.unit_of_work import AbstractUnitOfWork
from app.core.database.dependencies import get_uow
from app.core.pagination.params import PaginationParams
from app.core.pagination.schemas import PaginationMetadata
from app.modules.catalog.contracts.services.product_attribute import (
    AbstractProductAttributeService,
)
from app.modules.catalog.dependencies.product_attribute import (
    get_product_attribute_service,
)
from app.modules.catalog.dtos.product_attribute import (
    CreateAttributeOptionCommand,
    CreateProductAttributeCommand,
    UpdateAttributeOptionCommand,
    UpdateProductAttributeCommand,
)
from app.modules.catalog.enums import AttributeDataType
from app.modules.catalog.schemas.product_attribute import (
    CreateProductAttributeRequest,
    ProductAttributeListItemResponse,
    ProductAttributeListResponse,
    ProductAttributeOptionResponse,
    ProductAttributeResponse,
    UpdateProductAttributeRequest,
)

router = APIRouter(prefix="/attributes")


@router.get(
    "",
    response_model=ProductAttributeListResponse,
    status_code=status.HTTP_200_OK,
)
async def list_product_attributes(
    pagination: Annotated[PaginationParams, Depends()],
    service: Annotated[
        AbstractProductAttributeService,
        Depends(get_product_attribute_service),
    ],
    search: Annotated[
        str | None,
        Query(min_length=1, max_length=150),
    ] = None,
    data_type: AttributeDataType | None = None,
) -> ProductAttributeListResponse:
    offset = (pagination.page - 1) * pagination.page_size

    result = await service.list(
        offset=offset,
        limit=pagination.page_size,
        search=search,
        data_type=data_type,
    )

    total_pages = (
        result.total_items + pagination.page_size - 1
    ) // pagination.page_size

    return ProductAttributeListResponse(
        items=[
            ProductAttributeListItemResponse(
                attribute_id=item.attribute_id,
                name=item.name,
                slug=item.slug,
                description=item.description,
                data_type=item.data_type,
                unit=item.unit,
                is_custom_allowed=item.is_custom_allowed,
            )
            for item in result.items
        ],
        pagination=PaginationMetadata(
            page=pagination.page,
            page_size=pagination.page_size,
            total_items=result.total_items,
            total_pages=total_pages,
            has_previous=pagination.page > 1,
            has_next=pagination.page < total_pages,
        ),
    )


@router.get(
    "/{attribute_id}",
    response_model=ProductAttributeResponse,
    status_code=status.HTTP_200_OK,
)
async def get_product_attribute(
    attribute_id: uuid.UUID,
    service: Annotated[
        AbstractProductAttributeService,
        Depends(get_product_attribute_service),
    ],
) -> ProductAttributeResponse:
    result = await service.get(attribute_id)

    return ProductAttributeResponse(
        attribute_id=result.attribute_id,
        name=result.name,
        slug=result.slug,
        data_type=result.data_type,
        unit=result.unit,
        description=result.description,
        is_custom_allowed=result.is_custom_allowed,
        options=[
            ProductAttributeOptionResponse(
                option_id=item.option_id,
                label=item.label,
                value=item.value,
                display_order=item.display_order,
            )
            for item in result.options
        ],
    )


@router.patch(
    "/{attribute_id}",
    response_model=ProductAttributeResponse,
    status_code=status.HTTP_200_OK,
)
async def update_product_attribute(
    attribute_id: uuid.UUID,
    payload: UpdateProductAttributeRequest,
    service: Annotated[
        AbstractProductAttributeService,
        Depends(get_product_attribute_service),
    ],
    uow: Annotated[
        AbstractUnitOfWork,
        Depends(get_uow),
    ],
) -> ProductAttributeResponse:
    command = UpdateProductAttributeCommand(
        attribute_id=attribute_id,
        name=payload.name,
        description=payload.description,
        data_type=payload.data_type,
        unit=payload.unit,
        is_custom_allowed=payload.is_custom_allowed,
        options=(
            tuple(
                UpdateAttributeOptionCommand(
                    option_id=item.option_id,
                    label=item.label,
                    value=item.value,
                    display_order=item.display_order,
                )
                for item in payload.options
            )
            if "options" in payload.model_fields_set and payload.options is not None
            else None
        ),
        provided_fields=frozenset(payload.model_fields_set),
    )

    result = await service.update(command)

    await uow.commit()

    return ProductAttributeResponse(
        attribute_id=result.attribute_id,
        name=result.name,
        slug=result.slug,
        description=result.description,
        data_type=result.data_type,
        unit=result.unit,
        is_custom_allowed=result.is_custom_allowed,
        options=[
            ProductAttributeOptionResponse(
                option_id=item.option_id,
                label=item.label,
                value=item.value,
                display_order=item.display_order,
            )
            for item in result.options
        ],
    )


@router.post(
    "",
    response_model=ProductAttributeResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_product_attribute(
    payload: CreateProductAttributeRequest,
    service: Annotated[
        AbstractProductAttributeService,
        Depends(get_product_attribute_service),
    ],
    uow: Annotated[
        AbstractUnitOfWork,
        Depends(get_uow),
    ],
) -> ProductAttributeResponse:
    command = CreateProductAttributeCommand(
        name=payload.name,
        description=payload.description,
        data_type=payload.data_type,
        unit=payload.unit,
        is_custom_allowed=payload.is_custom_allowed,
        options=tuple(
            CreateAttributeOptionCommand(
                label=item.label,
                value=item.value,
                display_order=item.display_order,
            )
            for item in payload.options
        ),
    )

    result = await service.create(command)

    await uow.commit()

    return ProductAttributeResponse(
        attribute_id=result.attribute_id,
        name=result.name,
        slug=result.slug,
        description=result.description,
        data_type=result.data_type,
        unit=result.unit,
        is_custom_allowed=result.is_custom_allowed,
        options=[
            ProductAttributeOptionResponse(
                option_id=item.option_id,
                label=item.label,
                value=item.value,
                display_order=item.display_order,
            )
            for item in result.options
        ],
    )


@router.delete(
    "/{attribute_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_product_attribute(
    attribute_id: uuid.UUID,
    service: Annotated[
        AbstractProductAttributeService,
        Depends(get_product_attribute_service),
    ],
    uow: Annotated[AbstractUnitOfWork, Depends(get_uow)],
) -> None:
    await service.delete(attribute_id)
    await uow.commit()
