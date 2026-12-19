
from abc import ABC, abstractmethod

from app.modules.review.dtos.public_review import (
    PublicReviewListResult,
    ReviewSummaryResult,
    SubmitReviewCommand,
    SubmitReviewResult,
)


class AbstractPublicReviewService(ABC):
    @abstractmethod
    async def submit(
        self,
        command: SubmitReviewCommand,
    ) -> SubmitReviewResult:
        raise NotImplementedError

    @abstractmethod
    async def list_public(
        self,
        page: int,
        page_size: int,
        featured_only: bool = False,
        min_rating: int | None = None,
    ) -> PublicReviewListResult:
        raise NotImplementedError

    @abstractmethod
    async def get_public_summary(self) -> ReviewSummaryResult:
        raise NotImplementedError
