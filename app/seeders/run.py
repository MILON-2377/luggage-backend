# app/seeders/run.py
import asyncio
import logging

import app.core.database.models
from app.core.database.session import AsyncSessionLocal
from app.seeders.authentication import seed_authentication
from app.seeders.catalog import seed_catalog

logger = logging.getLogger(__name__)


async def run_seeders() -> None:
    async with AsyncSessionLocal() as session:
        async with session.begin():
            await seed_authentication(session)
            await seed_catalog(session)
    logger.info("Database seeding completed successfully.")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(run_seeders())