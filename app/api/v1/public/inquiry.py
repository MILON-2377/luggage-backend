import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response, status

from app.core.contracts.database.unit_of_work import AbstractUnitOfWork
from app.core.database.dependencies import get_uow
from app.core.rate_limit.client_identity import get_client_ip
from app.core.rate_limit.dependencies import rate_limit
from app.core.rate_limit.policies import RateLimitPolicyName
from app.modules.inquiry.contracts.services.inquiry import AbstractInquiryService
from app.modules.inquiry.dependencies.inquiry import get_inquiry_service
from app.modules.inquiry.dependencies.public_attachment import (
    ensure_public_attachment_upload,
)
from app.modules.inquiry.dtos.public_inquiry import (
    CreatePublicInquiryCommand,
    CreatePublicInquiryItemCommand,
)
from app.modules.inquiry.schemas.public_inquiry import (
    CreatePublicInquiryRequest,
    CreatePublicInquiryResponse,
)
from app.modules.inquiry.schemas.public_inquiry_attachment import (
    ConfirmPublicInquiryAttachmentResponse,
    CreatePublicInquiryAttachmentUploadRequest,
    CreatePublicInquiryAttachmentUploadResponse,
)
from app.modules.inquiry.services.helpers.inquiry_number import (
    generate_inquiry_number,
)
from app.modules.media.contracts.services.media import AbstractMediaService
from app.modules.media.dependencies.media import get_media_service
from app.modules.media.dependencies.uow import get_media_uow
from app.modules.media.dtos.upload import CreateUploadDTO

router = APIRouter(prefix="/inquiries")

MAX_USER_AGENT_LENGTH = 1000


@router.post(
    "",
    response_model=CreatePublicInquiryResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit(RateLimitPolicyName.INQUIRY_SUBMISSION))],
)
async def create_public_inquiry(
    payload: CreatePublicInquiryRequest,
    request: Request,
    response: Response,
    service: Annotated[
        AbstractInquiryService,
        Depends(get_inquiry_service),
    ],
    uow: Annotated[
        AbstractUnitOfWork,
        Depends(get_uow),
    ],
) -> CreatePublicInquiryResponse:
    response.headers["Cache-Control"] = "no-store"

    if payload.website:
        return CreatePublicInquiryResponse(
            inquiry_id=uuid.uuid4(),
            inquiry_number=generate_inquiry_number(),
        )

    user_agent = request.headers.get("user-agent")

    result = await service.create_public_inquiry(
        CreatePublicInquiryCommand(
            customer_name=payload.customer_name,
            company_name=payload.company_name,
            email=payload.email,
            phone=payload.phone,
            country=payload.country,
            subject=payload.subject,
            message=payload.message,
            source=payload.source,
            items=tuple(
                CreatePublicInquiryItemCommand(
                    product_id=item.product_id,
                    product_variant_id=item.product_variant_id,
                    product_name=item.product_name,
                    quantity=item.quantity,
                    target_price=item.target_price,
                    currency=item.currency,
                    specifications=item.specifications,
                )
                for item in payload.items
            ),
            attachment_ids=tuple(payload.attachment_ids),
            ip_address=get_client_ip(request),
            user_agent=user_agent[:MAX_USER_AGENT_LENGTH] if user_agent else None,
        )
    )

    await uow.commit()

    return CreatePublicInquiryResponse(
        inquiry_id=result.inquiry_id,
        inquiry_number=result.inquiry_number,
    )


@router.post(
    "/attachments",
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
    "/attachments/{media_asset_id}/confirm",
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