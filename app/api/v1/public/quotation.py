from ipaddress import ip_address
from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from starlette.requests import Request

from app.core.database.unit_of_work import UnitOfWork
from app.core.rate_limit.dependencies import rate_limit
from app.core.rate_limit.policies import RateLimitPolicyName
from app.modules.quotation.dependencies.public_quotation import (
    get_public_quotation_service,
)
from app.modules.quotation.dependencies.uow import get_quotation_uow
from app.modules.quotation.dtos.public_quotation import (
    AcceptPublicQuotationCommand,
    CreatePublicQuotationChangeRequestCommand,
    GetPublicQuotationPDFQuery,
    GetPublicQuotationQuery,
    RejectPublicQuotationCommand,
)
from app.modules.quotation.schemas.public_quotation import (
    AcceptPublicQuotationRequest,
    AcceptPublicQuotationResponse,
    CreatePublicQuotationChangeRequestRequest,
    CreatePublicQuotationChangeRequestResponse,
    PublicQuotationResponse,
    RejectPublicQuotationRequest,
    RejectPublicQuotationResponse,
)
from app.modules.quotation.services.public_quotation import (
    PublicQuotationService,
)

router = APIRouter(prefix="/quotations")


@router.get(
    "/{token}",
    response_model=PublicQuotationResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(rate_limit(RateLimitPolicyName.PUBLIC_API))],
)
async def get_public_quotation(
    token: str,
    response: Response,
    service: Annotated[
        PublicQuotationService,
        Depends(get_public_quotation_service),
    ],
    uow: Annotated[
        UnitOfWork,
        Depends(get_quotation_uow),
    ],
) -> PublicQuotationResponse:
    result = await service.get_quotation(GetPublicQuotationQuery(token=token))

    await uow.commit()

    response.headers["Cache-Control"] = "no-store"

    return PublicQuotationResponse.model_validate(result)


@router.get(
    "/{token}/pdf",
    response_class=Response,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(rate_limit(RateLimitPolicyName.PUBLIC_API))],
)
async def get_public_quotation_pdf(
    token: str,
    service: Annotated[
        PublicQuotationService,
        Depends(get_public_quotation_service),
    ],
    uow: Annotated[
        UnitOfWork,
        Depends(get_quotation_uow),
    ],
) -> Response:
    pdf = await service.get_quotation_pdf(GetPublicQuotationPDFQuery(token=token))

    await uow.commit()

    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={
            "Content-Disposition": ('attachment; filename="quotation.pdf"'),
            "Cache-Control": "no-store",
        },
    )


@router.post(
    "/{token}/accept",
    response_model=AcceptPublicQuotationResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(rate_limit(RateLimitPolicyName.PUBLIC_API))],
)
async def accept_public_quotation(
    token: str,
    payload: AcceptPublicQuotationRequest,
    request: Request,
    service: Annotated[
        PublicQuotationService,
        Depends(get_public_quotation_service),
    ],
    uow: Annotated[
        UnitOfWork,
        Depends(get_quotation_uow),
    ],
) -> AcceptPublicQuotationResponse:
    client_host = request.client.host if request.client else None
    client_ip = ip_address(client_host) if client_host else None

    result = await service.accept_quotation(
        AcceptPublicQuotationCommand(
            token=token,
            accepted_by_name=payload.accepted_by_name,
            accepted_by_email=str(payload.accepted_by_email),
            ip_address=client_ip,
            user_agent=request.headers.get("user-agent"),
        )
    )

    await uow.commit()

    return AcceptPublicQuotationResponse.model_validate(result)


@router.post(
    "/{token}/reject",
    response_model=RejectPublicQuotationResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(rate_limit(RateLimitPolicyName.PUBLIC_API))],
)
async def reject_public_quotation(
    token: str,
    payload: RejectPublicQuotationRequest,
    request: Request,
    service: Annotated[
        PublicQuotationService,
        Depends(get_public_quotation_service),
    ],
    uow: Annotated[
        UnitOfWork,
        Depends(get_quotation_uow),
    ],
) -> RejectPublicQuotationResponse:
    client_host = request.client.host if request.client else None
    client_ip = ip_address(client_host) if client_host else None

    result = await service.reject_quotation(
        RejectPublicQuotationCommand(
            token=token,
            rejected_by_name=payload.rejected_by_name,
            rejected_by_email=str(payload.rejected_by_email),
            reason=payload.reason,
            ip_address=client_ip,
            user_agent=request.headers.get("user-agent"),
        )
    )

    await uow.commit()

    return RejectPublicQuotationResponse.model_validate(result)


@router.post(
    "/{token}/change-requests",
    response_model=CreatePublicQuotationChangeRequestResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit(RateLimitPolicyName.PUBLIC_API))],
)
async def create_public_quotation_change_request(
    token: str,
    payload: CreatePublicQuotationChangeRequestRequest,
    request: Request,
    service: Annotated[
        PublicQuotationService,
        Depends(get_public_quotation_service),
    ],
    uow: Annotated[
        UnitOfWork,
        Depends(get_quotation_uow),
    ],
) -> CreatePublicQuotationChangeRequestResponse:
    client_host = request.client.host if request.client else None
    client_ip = ip_address(client_host) if client_host else None

    result = await service.create_change_request(
        CreatePublicQuotationChangeRequestCommand(
            token=token,
            requested_by_name=payload.requested_by_name,
            requested_by_email=str(payload.requested_by_email),
            message=payload.message,
            ip_address=client_ip,
            user_agent=request.headers.get("user-agent"),
        )
    )

    await uow.commit()

    return CreatePublicQuotationChangeRequestResponse.model_validate(result)
