import uuid
from abc import abstractmethod

from app.core.contracts.database.repository import AbstractRepository
from app.modules.catalog.models.product import Product
from app.modules.catalog.models.product_variant import ProductVariant


class AbstractProductRepository(AbstractRepository):
    @abstractmethod
    def create(self, product: Product) -> None:
        raise NotImplementedError

    @abstractmethod
    async def get_by_id(
        self,
        product_id: uuid.UUID,
    ) -> Product | None:
        raise NotImplementedError

    @abstractmethod
    async def get_by_id_with_details(
        self,
        product_id: uuid.UUID,
    ) -> Product | None:
        raise NotImplementedError

    @abstractmethod
    async def get_by_product_code(
        self,
        product_code: str,
    ) -> Product | None:
        raise NotImplementedError

    @abstractmethod
    async def get_by_slug(
        self,
        slug: str,
    ) -> Product | None:
        raise NotImplementedError

    @abstractmethod
    async def get_variants_by_skus(
        self,
        skus: list[str],
    ) -> list[ProductVariant]:
        raise NotImplementedError

    @abstractmethod
    async def get_by_product_code_excluding(
        self,
        product_code: str,
        exclude_product_id: uuid.UUID,
    ) -> Product | None:
        raise NotImplementedError
