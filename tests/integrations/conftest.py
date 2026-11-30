from collections.abc import AsyncGenerator

import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database.session import AsyncSessionLocal
from app.integrations.redis.client import redis_manager


@pytest_asyncio.fixture(scope="session", loop_scope="session", autouse=True)
async def redis_connection() -> AsyncGenerator[None, None]:
    await redis_manager.connect()
    yield
    await redis_manager.disconnect()


@pytest_asyncio.fixture
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        yield session