import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import RedirectResponse

from app.core.contracts.database.unit_of_work import AbstractUnitOfWork
from app.core.database.dependencies import get_uow
from app.core.pagination.params import PaginationParams
from app.core.pagination.schemas import PaginationMetadata
from app.modules.inquiry.contracts.services.inquiry import AbstractInquiryService
from app.modules.inquiry.dependencies.inquiry import get_inquiry_service
from app.modules.inquiry.dtos.inquiry import (
    AssignInquiryCommand,
    ListInquiriesQuery,
    UpdateInquiryStatusCommand,
)
from app.modules.inquiry.schemas.inquiry import (
    AssignInquiryRequest,
    InquiryDetailResponse,
    InquiryListItemResponse,
    InquiryListResponse,
    InquirySummaryResponse,
    ListInquiriesParams,
    UpdateInquiryStatusRequest,
)

router = APIRouter(prefix="/inquiries")


@router.get(
    "",
    response_model=InquiryListResponse,
    status_code=status.HTTP_200_OK,
)
async def list_inquiries(
    pagination: Annotated[PaginationParams, Depends()],
    filters: Annotated[ListInquiriesParams, Query()],
    service: Annotated[
        AbstractInquiryService,
        Depends(get_inquiry_service),
    ],
) -> InquiryListResponse:
    result = await service.list_inquiries(
        ListInquiriesQuery(
            page=pagination.page,
            page_size=pagination.page_size,
            search=filters.search,
            statuses=tuple(filters.status),
            source=filters.source,
            assigned_to=filters.assigned_to,
            unassigned=filters.unassigned,
            created_from=filters.created_from,
            created_to=filters.created_to,
            has_attachments=filters.has_attachments,
        )
    )

    return InquiryListResponse(
        items=[
            InquiryListItemResponse(
                inquiry_id=item.inquiry_id,
                inquiry_number=item.inquiry_number,
                customer_name=item.customer_name,
                company_name=item.company_name,
                email=item.email,
                country=item.country,
                subject=item.subject,
                status=item.status,
                source=item.source,
                assigned_to=item.assigned_to,
                item_count=item.item_count,
                attachment_count=item.attachment_count,
                created_at=item.created_at,
            )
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


@router.get(
    "/summary",
    response_model=InquirySummaryResponse,
    status_code=status.HTTP_200_OK,
)
async def get_inquiry_summary(
    service: Annotated[
        AbstractInquiryService,
        Depends(get_inquiry_service),
    ],
) -> InquirySummaryResponse:
    result = await service.get_summary()

    return InquirySummaryResponse.model_validate(result)


@router.get(
    "/{inquiry_id}",
    response_model=InquiryDetailResponse,
    status_code=status.HTTP_200_OK,
)
async def get_inquiry(
    inquiry_id: uuid.UUID,
    service: Annotated[
        AbstractInquiryService,
        Depends(get_inquiry_service),
    ],
) -> InquiryDetailResponse:
    result = await service.get_by_id(inquiry_id)

    return InquiryDetailResponse.model_validate(result)


@router.get(
    "/{inquiry_id}/attachments/{attachment_id}/download",
    status_code=status.HTTP_302_FOUND,
    response_class=RedirectResponse,
)
async def download_inquiry_attachment(
    inquiry_id: uuid.UUID,
    attachment_id: uuid.UUID,
    service: Annotated[
        AbstractInquiryService,
        Depends(get_inquiry_service),
    ],
) -> RedirectResponse:
    result = await service.get_attachment_download(inquiry_id, attachment_id)

    return RedirectResponse(
        url=result.url,
        status_code=status.HTTP_302_FOUND,
        headers={
            "Cache-Control": "no-store",
            "Pragma": "no-cache",
        },
    )


@router.patch(
    "/{inquiry_id}/status",
    response_model=InquiryDetailResponse,
    status_code=status.HTTP_200_OK,
)
async def update_inquiry_status(
    inquiry_id: uuid.UUID,
    payload: UpdateInquiryStatusRequest,
    service: Annotated[
        AbstractInquiryService,
        Depends(get_inquiry_service),
    ],
    uow: Annotated[
        AbstractUnitOfWork,
        Depends(get_uow),
    ],
) -> InquiryDetailResponse:
    result = await service.update_status(
        UpdateInquiryStatusCommand(
            inquiry_id=inquiry_id,
            status=payload.status,
        )
    )

    await uow.commit()

    return InquiryDetailResponse.model_validate(result)


@router.patch(
    "/{inquiry_id}/assignment",
    response_model=InquiryDetailResponse,
    status_code=status.HTTP_200_OK,
)
async def assign_inquiry(
    inquiry_id: uuid.UUID,
    payload: AssignInquiryRequest,
    service: Annotated[
        AbstractInquiryService,
        Depends(get_inquiry_service),
    ],
    uow: Annotated[
        AbstractUnitOfWork,
        Depends(get_uow),
    ],
) -> InquiryDetailResponse:
    result = await service.assign(
        AssignInquiryCommand(
            inquiry_id=inquiry_id,
            assigned_to=payload.assigned_to,
        )
    )

    await uow.commit()

    return InquiryDetailResponse.model_validate(result)


@router.delete(
    "/{inquiry_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_inquiry(
    inquiry_id: uuid.UUID,
    service: Annotated[
        AbstractInquiryService,
        Depends(get_inquiry_service),
    ],
    uow: Annotated[
        AbstractUnitOfWork,
        Depends(get_uow),
    ],
) -> None:
    await service.delete(inquiry_id)

    await uow.commit()


@router.post(
    "/{inquiry_id}/restore",
    response_model=InquiryDetailResponse,
    status_code=status.HTTP_200_OK,
)
async def restore_inquiry(
    inquiry_id: uuid.UUID,
    service: Annotated[
        AbstractInquiryService,
        Depends(get_inquiry_service),
    ],
    uow: Annotated[
        AbstractUnitOfWork,
        Depends(get_uow),
    ],
) -> InquiryDetailResponse:
    result = await service.restore(inquiry_id)

    await uow.commit()

    return InquiryDetailResponse.model_validate(result)
