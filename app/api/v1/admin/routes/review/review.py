import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from pydantic import AwareDatetime

from app.core.contracts.database.unit_of_work import AbstractUnitOfWork
from app.core.pagination.params import PaginationParams
from app.core.pagination.schemas import PaginationMetadata
from app.core.rate_limit.dependencies import rate_limit
from app.core.rate_limit.policies import RateLimitPolicyName
from app.modules.authentication.dependencies.authorization import require_permission
from app.modules.authentication.dependencies.current_admin import CurrentAdmin
from app.modules.authentication.enums import PermissionAction, PermissionResource
from app.modules.review.contracts.services.review import AbstractReviewService
from app.modules.review.dependencies.review import get_review_service
from app.modules.review.dependencies.uow import get_review_uow
from app.modules.review.dtos.review import (
    ApproveReviewCommand,
    CreateReviewCommand,
    DeleteReviewCommand,
    RejectReviewCommand,
    ReorderReviewsCommand,
    RestoreReviewCommand,
    ReviewOrderItem,
    ReviewSortBy,
    ReviewSortOrder,
    SetReviewFeaturedCommand,
    UpdateReviewCommand,
)
from app.modules.review.enums import ReviewSource, ReviewStatus
from app.modules.review.schemas.review import (
    AdminReviewListResponse,
    AdminReviewResponse,
    CreateReviewRequest,
    RejectReviewRequest,
    ReorderReviewsRequest,
    ReorderReviewsResponse,
    RestoreReviewResponse,
    ReviewStatsResponse,
    ReviewStatusResponse,
    SetReviewFeaturedRequest,
    UpdateReviewRequest,
)

ServiceDep = Annotated[AbstractReviewService, Depends(get_review_service)]
UowDep = Annotated[AbstractUnitOfWork, Depends(get_review_uow)]

READ_REVIEWS = Depends(
    require_permission(PermissionResource.REVIEWS, PermissionAction.READ)
)
CREATE_REVIEWS = Depends(
    require_permission(PermissionResource.REVIEWS, PermissionAction.CREATE)
)
UPDATE_REVIEWS = Depends(
    require_permission(PermissionResource.REVIEWS, PermissionAction.UPDATE)
)
DELETE_REVIEWS = Depends(
    require_permission(PermissionResource.REVIEWS, PermissionAction.DELETE)
)


def _no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"


router = APIRouter(
    dependencies=[
        Depends(rate_limit(RateLimitPolicyName.AUTHENTICATED_API)),
        Depends(_no_store),
    ],
)


@router.get("", response_model=AdminReviewListResponse, status_code=status.HTTP_200_OK)
async def list_reviews(
    pagination: Annotated[PaginationParams, Depends()],
    _admin: Annotated[CurrentAdmin, READ_REVIEWS],
    service: ServiceDep,
    search: Annotated[str | None, Query(min_length=1, max_length=150)] = None,
    review_status: Annotated[ReviewStatus | None, Query(alias="status")] = None,
    source: ReviewSource | None = None,
    rating: Annotated[int | None, Query(ge=1, le=5)] = None,
    is_featured: bool | None = None,
    created_from: AwareDatetime | None = None,
    created_to: AwareDatetime | None = None,
    include_deleted: bool = False,
    sort_by: ReviewSortBy = "created_at",
    sort_order: ReviewSortOrder = "desc",
) -> AdminReviewListResponse:
    result = await service.list_reviews(
        page=pagination.page,
        page_size=pagination.page_size,
        search=search,
        status=review_status,
        source=source,
        rating=rating,
        is_featured=is_featured,
        created_from=created_from,
        created_to=created_to,
        include_deleted=include_deleted,
        sort_by=sort_by,
        sort_order=sort_order,
    )
    return AdminReviewListResponse(
        items=[AdminReviewResponse.model_validate(item) for item in result.items],
        pagination=PaginationMetadata(
            page=result.page,
            page_size=result.page_size,
            total_items=result.total_items,
            total_pages=result.total_pages,
            has_previous=result.has_previous,
            has_next=result.has_next,
        ),
    )


@router.get("/stats", response_model=ReviewStatsResponse, status_code=status.HTTP_200_OK)
async def get_review_stats(
    _admin: Annotated[CurrentAdmin, READ_REVIEWS],
    service: ServiceDep,
) -> ReviewStatsResponse:
    return ReviewStatsResponse.model_validate(await service.get_stats())


@router.post("", response_model=AdminReviewResponse, status_code=status.HTTP_201_CREATED)
async def create_review(
    payload: CreateReviewRequest,
    admin: Annotated[CurrentAdmin, CREATE_REVIEWS],
    service: ServiceDep,
    uow: UowDep,
) -> AdminReviewResponse:
    result = await service.create(
        CreateReviewCommand(
            reviewer_name=payload.reviewer_name,
            company_name=payload.company_name,
            country=payload.country,
            reviewer_email=payload.reviewer_email,
            avatar_media_id=payload.avatar_media_id,
            rating=payload.rating,
            title=payload.title,
            message=payload.message,
            is_featured=payload.is_featured,
            display_order=payload.display_order,
            created_by=admin.id,
        )
    )
    await uow.commit()
    return AdminReviewResponse.model_validate(result)


@router.put("/reorder", response_model=ReorderReviewsResponse, status_code=status.HTTP_200_OK)
async def reorder_reviews(
    payload: ReorderReviewsRequest,
    admin: Annotated[CurrentAdmin, UPDATE_REVIEWS],
    service: ServiceDep,
    uow: UowDep,
) -> ReorderReviewsResponse:
    result = await service.reorder(
        ReorderReviewsCommand(
            items=tuple(
                ReviewOrderItem(
                    review_id=item.review_id,
                    display_order=item.display_order,
                )
                for item in payload.items
            ),
            updated_by=admin.id,
        )
    )
    await uow.commit()
    return ReorderReviewsResponse.model_validate(result)


@router.get("/{review_id}", response_model=AdminReviewResponse, status_code=status.HTTP_200_OK)
async def get_review(
    review_id: uuid.UUID,
    _admin: Annotated[CurrentAdmin, READ_REVIEWS],
    service: ServiceDep,
) -> AdminReviewResponse:
    return AdminReviewResponse.model_validate(await service.get_by_id(review_id))


@router.patch("/{review_id}", response_model=AdminReviewResponse, status_code=status.HTTP_200_OK)
async def update_review(
    review_id: uuid.UUID,
    payload: UpdateReviewRequest,
    admin: Annotated[CurrentAdmin, UPDATE_REVIEWS],
    service: ServiceDep,
    uow: UowDep,
) -> AdminReviewResponse:
    result = await service.update(
        UpdateReviewCommand(
            review_id=review_id,
            changes=payload.model_dump(exclude_unset=True),
            updated_by=admin.id,
        )
    )
    await uow.commit()
    return AdminReviewResponse.model_validate(result)


@router.post("/{review_id}/approve", response_model=ReviewStatusResponse, status_code=status.HTTP_200_OK)
async def approve_review(
    review_id: uuid.UUID,
    admin: Annotated[CurrentAdmin, UPDATE_REVIEWS],
    service: ServiceDep,
    uow: UowDep,
) -> ReviewStatusResponse:
    result = await service.approve(
        ApproveReviewCommand(review_id=review_id, approved_by=admin.id)
    )
    await uow.commit()
    return ReviewStatusResponse.model_validate(result)


@router.post("/{review_id}/reject", response_model=ReviewStatusResponse, status_code=status.HTTP_200_OK)
async def reject_review(
    review_id: uuid.UUID,
    admin: Annotated[CurrentAdmin, UPDATE_REVIEWS],
    service: ServiceDep,
    uow: UowDep,
    payload: RejectReviewRequest | None = None,
) -> ReviewStatusResponse:
    result = await service.reject(
        RejectReviewCommand(
            review_id=review_id,
            rejected_by=admin.id,
            reason=payload.reason if payload is not None else None,
        )
    )
    await uow.commit()
    return ReviewStatusResponse.model_validate(result)


@router.put("/{review_id}/featured", response_model=ReviewStatusResponse, status_code=status.HTTP_200_OK)
async def set_review_featured(
    review_id: uuid.UUID,
    payload: SetReviewFeaturedRequest,
    admin: Annotated[CurrentAdmin, UPDATE_REVIEWS],
    service: ServiceDep,
    uow: UowDep,
) -> ReviewStatusResponse:
    result = await service.set_featured(
        SetReviewFeaturedCommand(
            review_id=review_id,
            is_featured=payload.is_featured,
            updated_by=admin.id,
        )
    )
    await uow.commit()
    return ReviewStatusResponse.model_validate(result)


@router.delete("/{review_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_review(
    review_id: uuid.UUID,
    admin: Annotated[CurrentAdmin, DELETE_REVIEWS],
    service: ServiceDep,
    uow: UowDep,
) -> None:
    await service.delete(
        DeleteReviewCommand(review_id=review_id, deleted_by=admin.id)
    )
    await uow.commit()


@router.post("/{review_id}/restore", response_model=RestoreReviewResponse, status_code=status.HTTP_200_OK)
async def restore_review(
    review_id: uuid.UUID,
    admin: Annotated[CurrentAdmin, UPDATE_REVIEWS],
    service: ServiceDep,
    uow: UowDep,
) -> RestoreReviewResponse:
    result = await service.restore(
        RestoreReviewCommand(review_id=review_id, restored_by=admin.id)
    )
    await uow.commit()
    return RestoreReviewResponse.model_validate(result)