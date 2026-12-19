from typing import Annotated

from fastapi import Depends

from app.core.database.dependencies import get_uow
from app.core.database.unit_of_work import UnitOfWork
from app.modules.authentication.repositories.registry import (
    register_authentication_repositories,
)
from app.modules.review.repositories.registry import (
    register_review_repositories,
)


def get_review_uow(
    uow: Annotated[UnitOfWork, Depends(get_uow)],
) -> UnitOfWork:
    register_review_repositories(uow)
    register_authentication_repositories(uow)
    return uow
