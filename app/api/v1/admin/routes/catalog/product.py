from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.core.contracts.database.unit_of_work import AbstractUnitOfWork
from app.core.database.dependencies import get_uow
from app.modules.catalog.contracts.services.product import AbstractProductService
from app.modules.catalog.dependencies.product import get_product_service
from app.modules.catalog.dtos.product import (
    CreateProductAttributeValueCommand,
    CreateProductAttributeValueOptionCommand,
    CreateProductCommand,
    CreateProductMediaCommand,
    CreateProductVariantCommand,
)
from app.modules.catalog.schemas.product import (
    CreateProductRequest,
    CreateProductResponse,
)

router = APIRouter(prefix="/products")


@router.post(
    "",
    response_model=CreateProductResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_product(
    payload: CreateProductRequest,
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

    result = await service.create(command)

    await uow.commit()

    return CreateProductResponse.model_validate(result)