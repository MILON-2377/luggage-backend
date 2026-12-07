# app/api/v1/admin/routes/quotation/quotation.py
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from pydantic import AwareDatetime

from app.core.contracts.database.unit_of_work import AbstractUnitOfWork
from app.core.database.dependencies import get_uow
from app.core.pagination.params import PaginationParams
from app.core.pagination.schemas import PaginationMetadata
from app.modules.authentication.dependencies.current_admin import CurrentAdmin
from app.modules.quotation.contracts.services.quotation import (
    AbstractQuotationService,
)
from app.modules.quotation.dependencies.quotation import get_quotation_service
from app.modules.quotation.dtos.quotation import (
    CreateQuotationCommand,
    CreateQuotationVersionCommand,
    CreateQuotationVersionItemCommand,
    QuotationSortBy,
    SendQuotationCommand,
    SortOrder,
    UpdateQuotationVersionCommand,
)
from app.modules.quotation.enums import QuotationStatus
from app.modules.quotation.schemas.quotation import (
    CreateQuotationRequest,
    CreateQuotationResponse,
    CreateQuotationVersionRequest,
    CreateQuotationVersionResponse,
    QuotationDetailResponse,
    QuotationListItemResponse,
    QuotationListResponse,
    SendQuotationResponse,
    UpdateQuotationVersionRequest,
    UpdateQuotationVersionResponse,
)

router = APIRouter(prefix="/quotations")


@router.get(
    "",
    response_model=QuotationListResponse,
    status_code=status.HTTP_200_OK,
)
async def list_quotations(
    pagination: Annotated[PaginationParams, Depends()],
    admin: CurrentAdmin,
    service: Annotated[
        AbstractQuotationService,
        Depends(get_quotation_service),
    ],
    search: Annotated[str | None, Query(min_length=1, max_length=150)] = None,
    quotation_status: Annotated[
        QuotationStatus | None,
        Query(alias="status"),
    ] = None,
    inquiry_id: uuid.UUID | None = None,
    created_from: AwareDatetime | None = None,
    created_to: AwareDatetime | None = None,
    expiring_within_days: Annotated[int | None, Query(ge=1, le=365)] = None,
    include_deleted: bool = False,
    sort_by: QuotationSortBy = "created_at",
    sort_order: SortOrder = "desc",
) -> QuotationListResponse:
    result = await service.list_quotations(
        page=pagination.page,
        page_size=pagination.page_size,
        search=search,
        status=quotation_status,
        inquiry_id=inquiry_id,
        created_from=created_from,
        created_to=created_to,
        expiring_within_days=expiring_within_days,
        include_deleted=include_deleted,
        sort_by=sort_by,
        sort_order=sort_order,
    )

    return QuotationListResponse(
        items=[QuotationListItemResponse.model_validate(item) for item in result.items],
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
    "/{quotation_id}",
    response_model=QuotationDetailResponse,
    status_code=status.HTTP_200_OK,
)
async def get_quotation(
    quotation_id: uuid.UUID,
    admin: CurrentAdmin,
    service: Annotated[
        AbstractQuotationService,
        Depends(get_quotation_service),
    ],
) -> QuotationDetailResponse:
    result = await service.get_by_id(quotation_id)

    return QuotationDetailResponse.model_validate(result, from_attributes=True)


@router.post(
    "/{quotation_id}/versions",
    response_model=CreateQuotationVersionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_quotation_version(
    quotation_id: uuid.UUID,
    payload: CreateQuotationVersionRequest,
    admin: CurrentAdmin,
    service: Annotated[
        AbstractQuotationService,
        Depends(get_quotation_service),
    ],
    uow: Annotated[
        AbstractUnitOfWork,
        Depends(get_uow),
    ],
) -> CreateQuotationVersionResponse:
    command = CreateQuotationVersionCommand(
        quotation_id=quotation_id,
        discount_amount=payload.discount_amount,
        shipping_cost=payload.shipping_cost,
        tax_amount=payload.tax_amount,
        currency=payload.currency,
        payment_terms=payload.payment_terms,
        delivery_terms=payload.delivery_terms,
        notes=payload.notes,
        items=tuple(
            CreateQuotationVersionItemCommand(
                product_id=item.product_id,
                product_variant_id=item.product_variant_id,
                product_name=item.product_name,
                product_code=item.product_code,
                description=item.description,
                quantity=item.quantity,
                unit_price=item.unit_price,
                discount_amount=item.discount_amount,
                specifications=item.specifications,
            )
            for item in payload.items
        ),
        created_by=admin.id,
    )

    result = await service.create_version(command)

    await uow.commit()

    return CreateQuotationVersionResponse.model_validate(result)


@router.post(
    "",
    response_model=CreateQuotationResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_quotation(
    payload: CreateQuotationRequest,
    admin: CurrentAdmin,
    service: Annotated[
        AbstractQuotationService,
        Depends(get_quotation_service),
    ],
    uow: Annotated[
        AbstractUnitOfWork,
        Depends(get_uow),
    ],
) -> CreateQuotationResponse:
    command = CreateQuotationCommand(
        inquiry_id=payload.inquiry_id,
        valid_until=payload.valid_until,
        created_by=admin.id,
    )

    result = await service.create(command)

    await uow.commit()

    return CreateQuotationResponse.model_validate(result)


@router.put(
    "/{quotation_id}/versions/current",
    response_model=UpdateQuotationVersionResponse,
    status_code=status.HTTP_200_OK,
)
async def update_quotation_version(
    quotation_id: uuid.UUID,
    payload: UpdateQuotationVersionRequest,
    admin: CurrentAdmin,
    service: Annotated[
        AbstractQuotationService,
        Depends(get_quotation_service),
    ],
    uow: Annotated[
        AbstractUnitOfWork,
        Depends(get_uow),
    ],
) -> UpdateQuotationVersionResponse:
    command = UpdateQuotationVersionCommand(
        quotation_id=quotation_id,
        discount_amount=payload.discount_amount,
        shipping_cost=payload.shipping_cost,
        tax_amount=payload.tax_amount,
        currency=payload.currency,
        payment_terms=payload.payment_terms,
        delivery_terms=payload.delivery_terms,
        notes=payload.notes,
        items=tuple(
            CreateQuotationVersionItemCommand(
                product_id=item.product_id,
                product_variant_id=item.product_variant_id,
                product_name=item.product_name,
                product_code=item.product_code,
                description=item.description,
                quantity=item.quantity,
                unit_price=item.unit_price,
                discount_amount=item.discount_amount,
                specifications=item.specifications,
            )
            for item in payload.items
        ),
    )

    result = await service.update_version(command)

    await uow.commit()

    return UpdateQuotationVersionResponse.model_validate(result)


@router.post(
    "/{quotation_id}/send",
    response_model=SendQuotationResponse,
    status_code=status.HTTP_200_OK,
)
async def send_quotation(
    quotation_id: uuid.UUID,
    admin: CurrentAdmin,
    service: Annotated[
        AbstractQuotationService,
        Depends(get_quotation_service),
    ],
    uow: Annotated[
        AbstractUnitOfWork,
        Depends(get_uow),
    ],
) -> SendQuotationResponse:
    command = SendQuotationCommand(
        quotation_id=quotation_id,
        sent_by=admin.id,
    )

    result = await service.send(command)

    await uow.commit()

    return SendQuotationResponse.model_validate(result)
