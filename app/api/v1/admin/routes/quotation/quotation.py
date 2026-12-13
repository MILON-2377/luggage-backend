import uuid
from collections.abc import Sequence
from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Response,
    status,
)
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
    CancelQuotationCommand,
    CreateQuotationAccessTokenCommand,
    CreateQuotationCommand,
    CreateQuotationVersionCommand,
    CreateQuotationVersionItemCommand,
    DeleteQuotationCommand,
    ExtendQuotationValidityCommand,
    GetInquiryQuotationsQuery,
    GetQuotationAccessTokensQuery,
    GetQuotationActivitiesQuery,
    GetQuotationVersionQuery,
    GetQuotationVersionsQuery,
    QuotationSortBy,
    RestoreQuotationCommand,
    RevokeAllQuotationAccessTokensCommand,
    RevokeQuotationAccessTokenCommand,
    SendQuotationCommand,
    SortOrder,
    UpdateQuotationCommand,
    UpdateQuotationVersionCommand,
)
from app.modules.quotation.enums import QuotationStatus
from app.modules.quotation.schemas.quotation import (
    CancelQuotationRequest,
    CancelQuotationResponse,
    CreateQuotationAccessTokenResponse,
    CreateQuotationRequest,
    CreateQuotationResponse,
    CreateQuotationVersionItemRequest,
    CreateQuotationVersionRequest,
    CreateQuotationVersionResponse,
    ExtendQuotationValidityRequest,
    ExtendQuotationValidityResponse,
    GetInquiryQuotationsResponse,
    GetQuotationAccessTokensResponse,
    GetQuotationActivitiesResponse,
    GetQuotationVersionResponse,
    GetQuotationVersionsResponse,
    InquiryQuotationListItemResponse,
    QuotationAccessTokenItemResponse,
    QuotationActivityItemResponse,
    QuotationDetailResponse,
    QuotationItemResponse,
    QuotationListItemResponse,
    QuotationListResponse,
    QuotationStatsResponse,
    QuotationVersionResponse,
    RestoreQuotationResponse,
    SendQuotationResponse,
    UpdateQuotationRequest,
    UpdateQuotationResponse,
    UpdateQuotationVersionRequest,
    UpdateQuotationVersionResponse,
)

router = APIRouter(prefix="/quotations")


def _to_item_commands(
    items: Sequence[CreateQuotationVersionItemRequest],
) -> tuple[CreateQuotationVersionItemCommand, ...]:
    return tuple(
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
        for item in items
    )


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
    "/stats",
    response_model=QuotationStatsResponse,
    status_code=status.HTTP_200_OK,
)
async def get_quotation_stats(
    admin: CurrentAdmin,
    service: Annotated[
        AbstractQuotationService,
        Depends(get_quotation_service),
    ],
) -> QuotationStatsResponse:
    result = await service.get_stats()

    return QuotationStatsResponse.model_validate(result)


@router.patch(
    "/{quotation_id}",
    response_model=UpdateQuotationResponse,
    status_code=status.HTTP_200_OK,
)
async def update_quotation(
    quotation_id: uuid.UUID,
    payload: UpdateQuotationRequest,
    admin: CurrentAdmin,
    service: Annotated[
        AbstractQuotationService,
        Depends(get_quotation_service),
    ],
    uow: Annotated[
        AbstractUnitOfWork,
        Depends(get_uow),
    ],
) -> UpdateQuotationResponse:
    command = UpdateQuotationCommand(
        quotation_id=quotation_id,
        valid_until=payload.valid_until,
    )

    result = await service.update(command)

    await uow.commit()

    return UpdateQuotationResponse.model_validate(result)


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


@router.delete(
    "/{quotation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_quotation(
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
) -> None:
    await service.delete(
        DeleteQuotationCommand(
            quotation_id=quotation_id,
            deleted_by=admin.id,
        )
    )

    await uow.commit()


@router.post(
    "/{quotation_id}/restore",
    response_model=RestoreQuotationResponse,
    status_code=status.HTTP_200_OK,
)
async def restore_quotation(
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
) -> RestoreQuotationResponse:
    result = await service.restore(
        RestoreQuotationCommand(
            quotation_id=quotation_id,
            restored_by=admin.id,
        )
    )

    await uow.commit()

    return RestoreQuotationResponse(
        quotation_id=result.quotation_id,
        restored_at=result.restored_at,
    )


@router.post(
    "/{quotation_id}/extend-validity",
    response_model=ExtendQuotationValidityResponse,
    status_code=status.HTTP_200_OK,
)
async def extend_quotation_validity(
    quotation_id: uuid.UUID,
    payload: ExtendQuotationValidityRequest,
    admin: CurrentAdmin,
    service: Annotated[
        AbstractQuotationService,
        Depends(get_quotation_service),
    ],
    uow: Annotated[
        AbstractUnitOfWork,
        Depends(get_uow),
    ],
) -> ExtendQuotationValidityResponse:
    command = ExtendQuotationValidityCommand(
        quotation_id=quotation_id,
        valid_until=payload.valid_until,
        extended_by=admin.id,
    )

    result = await service.extend_validity(command)

    await uow.commit()

    return ExtendQuotationValidityResponse.model_validate(result)


@router.post(
    "/{quotation_id}/cancel",
    response_model=CancelQuotationResponse,
    status_code=status.HTTP_200_OK,
)
async def cancel_quotation(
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
    payload: CancelQuotationRequest | None = None,
) -> CancelQuotationResponse:
    command = CancelQuotationCommand(
        quotation_id=quotation_id,
        cancelled_by=admin.id,
        reason=payload.reason if payload is not None else None,
    )

    result = await service.cancel(command)

    await uow.commit()

    return CancelQuotationResponse.model_validate(result)


@router.get(
    "/inquiries/{inquiry_id}/quotations",
    response_model=GetInquiryQuotationsResponse,
    status_code=status.HTTP_200_OK,
)
async def get_inquiry_quotations(
    inquiry_id: uuid.UUID,
    admin: CurrentAdmin,
    service: Annotated[
        AbstractQuotationService,
        Depends(get_quotation_service),
    ],
) -> GetInquiryQuotationsResponse:
    result = await service.get_by_inquiry_id(
        GetInquiryQuotationsQuery(
            inquiry_id=inquiry_id,
        )
    )

    return GetInquiryQuotationsResponse(
        inquiry_id=result.inquiry_id,
        items=[
            InquiryQuotationListItemResponse.model_validate(item)
            for item in result.items
        ],
        total_items=result.total_items,
    )


@router.get(
    "/{quotation_id}/versions",
    response_model=GetQuotationVersionsResponse,
    status_code=status.HTTP_200_OK,
)
async def get_quotation_versions(
    quotation_id: uuid.UUID,
    admin: CurrentAdmin,
    service: Annotated[
        AbstractQuotationService,
        Depends(get_quotation_service),
    ],
) -> GetQuotationVersionsResponse:
    result = await service.get_versions(
        GetQuotationVersionsQuery(
            quotation_id=quotation_id,
        )
    )

    return GetQuotationVersionsResponse(
        quotation_id=result.quotation_id,
        versions=[
            QuotationVersionResponse(
                version_id=version.version_id,
                version_number=version.version_number,
                subtotal=version.subtotal,
                discount_amount=version.discount_amount,
                shipping_cost=version.shipping_cost,
                tax_amount=version.tax_amount,
                total_amount=version.total_amount,
                currency=version.currency,
                payment_terms=version.payment_terms,
                delivery_terms=version.delivery_terms,
                notes=version.notes,
                created_at=version.created_at,
                items=[
                    QuotationItemResponse.model_validate(item) for item in version.items
                ],
            )
            for version in result.versions
        ],
        total_items=result.total_items,
    )


@router.get(
    "/{quotation_id}/versions/{version_id}",
    response_model=GetQuotationVersionResponse,
    status_code=status.HTTP_200_OK,
)
async def get_quotation_version(
    quotation_id: uuid.UUID,
    version_id: uuid.UUID,
    admin: CurrentAdmin,
    service: Annotated[AbstractQuotationService, Depends(get_quotation_service)],
) -> GetQuotationVersionResponse:
    result = await service.get_version(
        GetQuotationVersionQuery(
            quotation_id=quotation_id,
            version_id=version_id,
        )
    )

    return GetQuotationVersionResponse(
        quotation_id=result.quotation_id,
        version=QuotationVersionResponse.model_validate(result.version),
    )


@router.get(
    "/{quotation_id}/versions/{version_id}/pdf",
    response_class=Response,
    status_code=status.HTTP_200_OK,
)
async def get_quotation_version_pdf(
    quotation_id: uuid.UUID,
    version_id: uuid.UUID,
    admin: CurrentAdmin,
    service: Annotated[
        AbstractQuotationService,
        Depends(get_quotation_service),
    ],
) -> Response:
    pdf = await service.get_version_pdf(
        GetQuotationVersionQuery(
            quotation_id=quotation_id,
            version_id=version_id,
        )
    )

    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={
            "Content-Disposition": (
                f'attachment; filename="quotation-{quotation_id}-'
                f'version-{version_id}.pdf"'
            )
        },
    )


@router.get(
    "/{quotation_id}/access-tokens",
    response_model=GetQuotationAccessTokensResponse,
    status_code=status.HTTP_200_OK,
)
async def get_quotation_access_tokens(
    quotation_id: uuid.UUID,
    admin: CurrentAdmin,
    service: Annotated[
        AbstractQuotationService,
        Depends(get_quotation_service),
    ],
) -> GetQuotationAccessTokensResponse:
    result = await service.get_access_tokens(
        GetQuotationAccessTokensQuery(
            quotation_id=quotation_id,
        )
    )

    return GetQuotationAccessTokensResponse(
        quotation_id=result.quotation_id,
        items=[
            QuotationAccessTokenItemResponse.model_validate(item)
            for item in result.items
        ],
        total_items=result.total_items,
    )


@router.post(
    "/{quotation_id}/access-tokens",
    response_model=CreateQuotationAccessTokenResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_quotation_access_token(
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
) -> CreateQuotationAccessTokenResponse:
    result = await service.create_access_token(
        CreateQuotationAccessTokenCommand(
            quotation_id=quotation_id,
            created_by=admin.id,
        )
    )

    await uow.commit()

    return CreateQuotationAccessTokenResponse.model_validate(result)


@router.delete(
    "/{quotation_id}/access-tokens/{token_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def revoke_quotation_access_token(
    quotation_id: uuid.UUID,
    token_id: uuid.UUID,
    admin: CurrentAdmin,
    service: Annotated[
        AbstractQuotationService,
        Depends(get_quotation_service),
    ],
    uow: Annotated[
        AbstractUnitOfWork,
        Depends(get_uow),
    ],
) -> Response:
    await service.revoke_access_token(
        RevokeQuotationAccessTokenCommand(
            quotation_id=quotation_id,
            token_id=token_id,
            revoked_by=admin.id,
        )
    )
    await uow.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete(
    "/{quotation_id}/access-tokens",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def revoke_all_quotation_access_tokens(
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
) -> Response:
    await service.revoke_all_access_tokens(
        RevokeAllQuotationAccessTokensCommand(
            quotation_id=quotation_id,
            revoked_by=admin.id,
        )
    )
    await uow.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/{quotation_id}/activity",
    response_model=GetQuotationActivitiesResponse,
    status_code=status.HTTP_200_OK,
)
async def get_quotation_activities(
    quotation_id: uuid.UUID,
    admin: CurrentAdmin,
    service: Annotated[
        AbstractQuotationService,
        Depends(get_quotation_service),
    ],
) -> GetQuotationActivitiesResponse:
    result = await service.get_activities(
        GetQuotationActivitiesQuery(
            quotation_id=quotation_id,
        )
    )

    return GetQuotationActivitiesResponse(
        quotation_id=result.quotation_id,
        items=[
            QuotationActivityItemResponse.model_validate(item) for item in result.items
        ],
        total_items=result.total_items,
    )
