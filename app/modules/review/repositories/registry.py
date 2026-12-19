from app.core.contracts.database.unit_of_work import AbstractUnitOfWork
from app.modules.review.contracts.repositories.review import (
    AbstractReviewRepository,
)
from app.modules.review.repositories.review import ReviewRepository


def register_review_repositories(
    uow: AbstractUnitOfWork,
) -> None:
    if not uow.has_repository(AbstractReviewRepository):
        uow.register_repository(
            AbstractReviewRepository,
            ReviewRepository(uow.session),
        )