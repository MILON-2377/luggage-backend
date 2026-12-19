from typing import Annotated

from fastapi import Depends

from app.core.database.unit_of_work import UnitOfWork
from app.core.generators.dependencies import IDGeneratorDep
from app.modules.review.dependencies.uow import get_review_uow
from app.modules.review.services.review import ReviewService


def get_review_service(
    uow: Annotated[UnitOfWork, Depends(get_review_uow)],
    id_generator: IDGeneratorDep,
) -> ReviewService:
    return ReviewService(
        uow=uow,
        id_generator=id_generator,
    )


ReviewServiceDep = Annotated[
    ReviewService,
    Depends(get_review_service),
]