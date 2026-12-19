import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.core.contracts.database.unit_of_work import AbstractUnitOfWork
from app.core.pagination.params import PaginationParams
from app.core.pagination.schemas import PaginationMetadata
from app.core.rate_limit.dependencies import rate_limit
from app.core.rate_limit.policies import RateLimitPolicyName
from app.modules.review.contracts.services.public_review import (
    AbstractPublicReviewService,
)
from app.modules.review.dependencies.public_review import (
    get_client_ip_hash,
    get_public_review_service,
)
from app.modules.review.dependencies.uow import get_review_uow
from app.modules.review.dtos.public_review import SubmitReviewCommand
from app.modules.review.enums import ReviewStatus
from app.modules.review.schemas.public_review import (
    PublicReviewItemResponse,
    PublicReviewListResponse,
    ReviewSummaryResponse,
    SubmitReviewRequest,
    SubmitReviewResponse,
)

ServiceDep = Annotated[
    AbstractPublicReviewService,
    Depends(get_public_review_service),
]
UowDep = Annotated[AbstractUnitOfWork, Depends(get_review_uow)]


def _cache_briefly(response: Response) -> None:
    response.headers["Cache-Control"] = "public, max-age=60"


router = APIRouter(prefix="/reviews")


@router.post(
    "",
    response_model=SubmitReviewResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[
        Depends(rate_limit(RateLimitPolicyName.REVIEW_SUBMISSION)),
    ],
)
async def submit_review(
    payload: SubmitReviewRequest,
    response: Response,
    service: ServiceDep,
    uow: UowDep,
    ip_hash: Annotated[str | None, Depends(get_client_ip_hash)],
) -> SubmitReviewResponse:
    response.headers["Cache-Control"] = "no-store"

    if payload.website:
        return SubmitReviewResponse(
            review_id=uuid.uuid4(),
            status=ReviewStatus.PENDING,
        )

    result = await service.submit(
        SubmitReviewCommand(
            reviewer_name=payload.reviewer_name,
            company_name=payload.company_name,
            country=payload.country,
            reviewer_email=payload.reviewer_email,
            rating=payload.rating,
            title=payload.title,
            message=payload.message,
            ip_hash=ip_hash,
        )
    )

    await uow.commit()

    return SubmitReviewResponse.model_validate(result)


@router.get(
    "",
    response_model=PublicReviewListResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[
        Depends(rate_limit(RateLimitPolicyName.PUBLIC_API)),
        Depends(_cache_briefly),
    ],
)
async def list_reviews(
    pagination: Annotated[PaginationParams, Depends()],
    service: ServiceDep,
    featured_only: bool = False,
    min_rating: Annotated[int | None, Query(ge=1, le=5)] = None,
) -> PublicReviewListResponse:
    result = await service.list_public(
        page=pagination.page,
        page_size=pagination.page_size,
        featured_only=featured_only,
        min_rating=min_rating,
    )

    return PublicReviewListResponse(
        items=[
            PublicReviewItemResponse.model_validate(item)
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
    response_model=ReviewSummaryResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[
        Depends(rate_limit(RateLimitPolicyName.PUBLIC_API)),
        Depends(_cache_briefly),
    ],
)
async def get_review_summary(
    service: ServiceDep,
) -> ReviewSummaryResponse:
    result = await service.get_public_summary()

    return ReviewSummaryResponse.model_validate(result)