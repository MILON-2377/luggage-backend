import asyncio
import logging

from app.core.config import settings
from app.core.database.dependencies import get_uow
from app.core.generators.dependencies import get_id_generator
from app.modules.quotation.repositories.registry import (
    register_quotation_repositories,
)
from app.modules.quotation.services.quotation_expiry import QuotationExpiryService

logger = logging.getLogger(__name__)


async def run_quotation_expiry() -> None:
    uow_gen = get_uow()
    uow = await anext(uow_gen)
    try:
        register_quotation_repositories(uow)

        service = QuotationExpiryService(
            uow=uow,
            id_generator=get_id_generator(),
            settings=settings,
        )

        result = await service.run()
    finally:
        await uow_gen.aclose()

    logger.info("Quotation expiry finished: expired=%d", result.expired)


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    asyncio.run(run_quotation_expiry())


if __name__ == "__main__":
    main()
