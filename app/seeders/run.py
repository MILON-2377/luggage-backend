import asyncio

import app.core.database.models
from app.core.database.session import AsyncSessionLocal
from app.seeders.authentication import seed_authentication


async def run_seeders() -> None:
    async with AsyncSessionLocal() as session:
        async with session.begin():
            await seed_authentication(session)


if __name__ == "__main__":
    asyncio.run(run_seeders())
