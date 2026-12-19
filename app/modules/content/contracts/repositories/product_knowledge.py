from abc import abstractmethod

from app.core.contracts.database.repository import AbstractRepository
from app.modules.catalog.models.product import Product


class AbstractProductKnowledgeRepository(AbstractRepository):
    @abstractmethod
    async def search_published_products(
        self,
        term: str,
        limit: int,
    ) -> list[Product]:
        raise NotImplementedError

    @abstractmethod
    async def get_published_product_by_code(
        self,
        product_code: str,
    ) -> Product | None:
        raise NotImplementedError