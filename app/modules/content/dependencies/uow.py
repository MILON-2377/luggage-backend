from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends

from app.core.database.dependencies import get_uow
from app.core.database.session import AsyncSessionLocal
from app.core.database.unit_of_work import UnitOfWork
from app.modules.content.repositories.registry import register_content_repositories


def get_content_uow(
    uow: Annotated[UnitOfWork, Depends(get_uow)],
) -> UnitOfWork:
    register_content_repositories(uow)
    return uow


@asynccontextmanager
async def open_content_uow() -> AsyncIterator[UnitOfWork]:
    async with AsyncSessionLocal() as session, UnitOfWork(session) as uow:
        register_content_repositories(uow)
        yield uow
