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
from app.modules.inquiry.dtos.public_inquiry import (
    CreatePublicInquiryCommand,
    CreatePublicInquiryItemCommand,
)
from app.modules.inquiry.schemas.public_inquiry import (
    CreatePublicInquiryRequest,
    CreatePublicInquiryResponse,
)
from app.modules.inquiry.services.helpers.inquiry_number import (
    generate_inquiry_number,
)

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
