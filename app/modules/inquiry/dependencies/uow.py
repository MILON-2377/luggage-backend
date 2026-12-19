
from typing import Annotated

from fastapi import Depends

from app.core.database.dependencies import get_uow
from app.core.database.unit_of_work import UnitOfWork
from app.modules.authentication.repositories.registry import (
    register_authentication_repositories,
)
from app.modules.catalog.repositories.registry import (
    register_catalog_repositories,
)
from app.modules.inquiry.repositories.registry import (
    register_inquiry_repositories,
)
from app.modules.media.repositories.registry import (
    register_media_repositories,
)


def get_inquiry_uow(
    uow: Annotated[UnitOfWork, Depends(get_uow)],
) -> UnitOfWork:
    register_authentication_repositories(uow)
    register_catalog_repositories(uow)
    register_inquiry_repositories(uow)
    register_media_repositories(uow)
    return uow
