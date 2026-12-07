import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from app.core.contracts.database.unit_of_work import AbstractUnitOfWork
from app.core.rate_limit.dependencies import rate_limit
from app.core.rate_limit.policies import RateLimitPolicyName
from app.modules.inquiry.dependencies.public_attachment import (
    ensure_public_attachment_upload,
)
from app.modules.inquiry.schemas.public_inquiry_attachment import (
    ConfirmPublicInquiryAttachmentResponse,
    CreatePublicInquiryAttachmentUploadRequest,
    CreatePublicInquiryAttachmentUploadResponse,
)
from app.modules.media.contracts.services.media import AbstractMediaService
from app.modules.media.dependencies.media import get_media_service
from app.modules.media.dependencies.uow import get_media_uow
from app.modules.media.dtos.upload import CreateUploadDTO

router = APIRouter(prefix="/inquiries/attachments")


@router.post(
    "",
    response_model=CreatePublicInquiryAttachmentUploadResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[
        Depends(rate_limit(RateLimitPolicyName.INQUIRY_ATTACHMENT_UPLOAD)),
    ],
)
async def create_public_inquiry_attachment_upload(
    payload: CreatePublicInquiryAttachmentUploadRequest,
    response: Response,
    service: Annotated[AbstractMediaService, Depends(get_media_service)],
    uow: Annotated[AbstractUnitOfWork, Depends(get_media_uow)],
) -> CreatePublicInquiryAttachmentUploadResponse:
    result = await service.create_upload(
        CreateUploadDTO(
            original_filename=payload.original_filename,
            media_type=payload.media_type,
            mime_type=payload.mime_type,
            file_size=payload.file_size,
            uploaded_by=None,
        )
    )

    await uow.commit()

    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"

    return CreatePublicInquiryAttachmentUploadResponse(
        media_asset_id=result.media_asset_id,
        upload_url=result.upload_url,
        upload_params=result.upload_params,
    )


@router.post(
    "/{media_asset_id}/confirm",
    response_model=ConfirmPublicInquiryAttachmentResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[
        Depends(rate_limit(RateLimitPolicyName.INQUIRY_ATTACHMENT_UPLOAD)),
        Depends(ensure_public_attachment_upload),
    ],
)
async def confirm_public_inquiry_attachment_upload(
    media_asset_id: uuid.UUID,
    response: Response,
    service: Annotated[AbstractMediaService, Depends(get_media_service)],
    uow: Annotated[AbstractUnitOfWork, Depends(get_media_uow)],
) -> ConfirmPublicInquiryAttachmentResponse:
    result = await service.confirm_upload(media_asset_id)

    await uow.commit()

    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"

    return ConfirmPublicInquiryAttachmentResponse(
        media_asset_id=result.media_asset_id,
        status=result.status,
    )
