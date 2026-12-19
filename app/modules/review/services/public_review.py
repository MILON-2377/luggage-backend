from datetime import UTC, datetime, timedelta
from math import ceil

from app.core.contracts.database.unit_of_work import AbstractUnitOfWork
from app.core.contracts.generators.id_generator import AbstractIDGenerator
from app.modules.review.contracts.repositories.review import (
    AbstractReviewRepository,
)
from app.modules.review.contracts.services.public_review import (
    AbstractPublicReviewService,
)
from app.modules.review.dtos.public_review import (
    PublicReviewItem,
    PublicReviewListFilters,
    PublicReviewListResult,
    ReviewSummaryResult,
    SubmitReviewCommand,
    SubmitReviewResult,
)
from app.modules.review.enums import ReviewSource, ReviewStatus
from app.modules.review.errors.public_review import ReviewRateLimitExceededError
from app.modules.review.models.review import Review

MAX_PUBLIC_SUBMISSIONS_PER_IP = 3
SUBMISSION_WINDOW = timedelta(hours=24)


class PublicReviewService(AbstractPublicReviewService):
    def __init__(
        self,
        uow: AbstractUnitOfWork,
        id_generator: AbstractIDGenerator,
    ) -> None:
        self.uow = uow
        self.id_generator = id_generator

    async def submit(
        self,
        command: SubmitReviewCommand,
    ) -> SubmitReviewResult:
        repository = self.uow.get_repository(AbstractReviewRepository)
        now = datetime.now(UTC)

        if command.ip_hash is not None:
            recent_count = await repository.count_submissions_by_ip_hash(
                ip_hash=command.ip_hash,
                since=now - SUBMISSION_WINDOW,
            )

            if recent_count >= MAX_PUBLIC_SUBMISSIONS_PER_IP:
                raise ReviewRateLimitExceededError()

        review = Review(
            id=self.id_generator.generate(),
            reviewer_name=command.reviewer_name,
            company_name=command.company_name,
            country=command.country,
            reviewer_email=command.reviewer_email,
            rating=command.rating,
            title=command.title,
            message=command.message,
            status=ReviewStatus.PENDING,
            is_featured=False,
            display_order=0,
            source=ReviewSource.PUBLIC,
            ip_hash=command.ip_hash,
        )

        repository.create(review)
        await self.uow.flush()

        return SubmitReviewResult(
            review_id=review.id,
            status=review.status.value,
        )

    async def list_public(
        self,
        page: int,
        page_size: int,
        featured_only: bool = False,
        min_rating: int | None = None,
    ) -> PublicReviewListResult:
        repository = self.uow.get_repository(AbstractReviewRepository)

        reviews, total_items = await repository.get_public_page(
            offset=(page - 1) * page_size,
            limit=page_size,
            filters=PublicReviewListFilters(
                featured_only=featured_only,
                min_rating=min_rating,
            ),
        )

        total_pages = ceil(total_items / page_size) if total_items else 0

        return PublicReviewListResult(
            items=tuple(self._to_public_item(review) for review in reviews),
            page=page,
            page_size=page_size,
            total_items=total_items,
            total_pages=total_pages,
            has_previous=page > 1,
            has_next=page < total_pages,
        )

    async def get_public_summary(self) -> ReviewSummaryResult:
        repository = self.uow.get_repository(AbstractReviewRepository)
        counts = await repository.get_public_rating_counts()

        rating_counts = {rating: counts.get(rating, 0) for rating in range(1, 6)}
        total_reviews = sum(rating_counts.values())

        average_rating = (
            round(
                sum(rating * count for rating, count in rating_counts.items())
                / total_reviews,
                2,
            )
            if total_reviews
            else None
        )

        return ReviewSummaryResult(
            total_reviews=total_reviews,
            average_rating=average_rating,
            rating_counts=rating_counts,
        )

    @staticmethod
    def _to_public_item(review: Review) -> PublicReviewItem:
        return PublicReviewItem(
            review_id=review.id,
            reviewer_name=review.reviewer_name,
            company_name=review.company_name,
            country=review.country,
            avatar_media_id=review.avatar_media_id,
            rating=review.rating,
            title=review.title,
            message=review.message,
            is_featured=review.is_featured,
            created_at=review.created_at,
        )