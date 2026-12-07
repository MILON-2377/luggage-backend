from typing import Annotated

from fastapi import Depends

from app.core.database.dependencies import get_uow
from app.core.database.unit_of_work import UnitOfWork
from app.modules.authentication.repositories.registry import (
    register_authentication_repositories,
)
from app.modules.quotation.repositories.registry import (
    register_quotation_repositories,
)


def get_quotation_uow(
    uow: Annotated[UnitOfWork, Depends(get_uow)],
) -> UnitOfWork:
    register_quotation_repositories(uow)
    register_authentication_repositories(uow)
    return uow
