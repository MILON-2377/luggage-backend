import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.core.contracts.database.unit_of_work import AbstractUnitOfWork
from app.core.database.dependencies import get_uow
from app.core.enums.record_status import RecordStatus
from app.core.pagination.params import PaginationParams
from app.core.pagination.schemas import PaginationMetadata
from app.modules.authentication.dependencies.current_admin import CurrentAdmin
from app.modules.content.contracts.services.faq import AbstractFaqService
from app.modules.content.dependencies.faq import get_faq_service
from app.modules.content.dtos.faq import (
    CreateFaqCommand,
    DeleteFaqCommand,
    ListFaqsQuery,
    RestoreFaqCommand,
    UpdateFaqCommand,
)
from app.modules.content.enums import Language
from app.modules.content.schemas.faq import (
    CreateFaqRequest,
    FaqCategoriesResponse,
    FaqListResponse,
    FaqResponse,
    UpdateFaqRequest,
)

router = APIRouter(prefix="/faqs")


@router.get(
    "",
    response_model=FaqListResponse,
    status_code=status.HTTP_200_OK,
)
async def list_faqs(
    pagination: Annotated[PaginationParams, Depends()],
    admin: CurrentAdmin,
    service: Annotated[AbstractFaqService, Depends(get_faq_service)],
    search: Annotated[str | None, Query(min_length=1, max_length=150)] = None,
    language: Language | None = None,
    category: Annotated[str | None, Query(min_length=1, max_length=100)] = None,
    faq_status: Annotated[list[RecordStatus] | None, Query(alias="status")] = None,
    include_deleted: bool = False,
) -> FaqListResponse:
    result = await service.list_faqs(
        ListFaqsQuery(
            page=pagination.page,
            page_size=pagination.page_size,
            search=search,
            language=language,
            category=category,
            statuses=tuple(faq_status or ()),
            include_deleted=include_deleted,
        )
    )

    return FaqListResponse(
        items=[FaqResponse.model_validate(item) for item in result.items],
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
    "/categories",
    response_model=FaqCategoriesResponse,
    status_code=status.HTTP_200_OK,
)
async def list_faq_categories(
    admin: CurrentAdmin,
    service: Annotated[AbstractFaqService, Depends(get_faq_service)],
    language: Language | None = None,
) -> FaqCategoriesResponse:
    result = await service.list_categories(language)

    return FaqCategoriesResponse(categories=list(result.categories))


@router.get(
    "/{faq_id}",
    response_model=FaqResponse,
    status_code=status.HTTP_200_OK,
)
async def get_faq(
    faq_id: uuid.UUID,
    admin: CurrentAdmin,
    service: Annotated[AbstractFaqService, Depends(get_faq_service)],
) -> FaqResponse:
    result = await service.get_by_id(faq_id)

    return FaqResponse.model_validate(result)


@router.post(
    "",
    response_model=FaqResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_faq(
    payload: CreateFaqRequest,
    admin: CurrentAdmin,
    service: Annotated[AbstractFaqService, Depends(get_faq_service)],
    uow: Annotated[AbstractUnitOfWork, Depends(get_uow)],
) -> FaqResponse:
    result = await service.create(
        CreateFaqCommand(
            language=payload.language,
            category=payload.category,
            question=payload.question,
            answer=payload.answer,
            display_order=payload.display_order,
            status=payload.status,
            created_by=admin.id,
        )
    )

    await uow.commit()

    return FaqResponse.model_validate(result)


@router.put(
    "/{faq_id}",
    response_model=FaqResponse,
    status_code=status.HTTP_200_OK,
)
async def update_faq(
    faq_id: uuid.UUID,
    payload: UpdateFaqRequest,
    admin: CurrentAdmin,
    service: Annotated[AbstractFaqService, Depends(get_faq_service)],
    uow: Annotated[AbstractUnitOfWork, Depends(get_uow)],
) -> FaqResponse:
    result = await service.update(
        UpdateFaqCommand(
            faq_id=faq_id,
            language=payload.language,
            category=payload.category,
            question=payload.question,
            answer=payload.answer,
            display_order=payload.display_order,
            status=payload.status,
            updated_by=admin.id,
        )
    )

    await uow.commit()

    return FaqResponse.model_validate(result)


@router.delete(
    "/{faq_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_faq(
    faq_id: uuid.UUID,
    admin: CurrentAdmin,
    service: Annotated[AbstractFaqService, Depends(get_faq_service)],
    uow: Annotated[AbstractUnitOfWork, Depends(get_uow)],
) -> Response:
    await service.delete(
        DeleteFaqCommand(
            faq_id=faq_id,
            deleted_by=admin.id,
        )
    )

    await uow.commit()

    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{faq_id}/restore",
    response_model=FaqResponse,
    status_code=status.HTTP_200_OK,
)
async def restore_faq(
    faq_id: uuid.UUID,
    admin: CurrentAdmin,
    service: Annotated[AbstractFaqService, Depends(get_faq_service)],
    uow: Annotated[AbstractUnitOfWork, Depends(get_uow)],
) -> FaqResponse:
    result = await service.restore(
        RestoreFaqCommand(
            faq_id=faq_id,
            restored_by=admin.id,
        )
    )

    await uow.commit()

    return FaqResponse.model_validate(result)