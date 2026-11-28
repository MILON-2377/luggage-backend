import uuid
from abc import abstractmethod

from app.core.contracts.database.repository import AbstractRepository
from app.modules.catalog.models.product_variant import ProductVariant


class AbstractProductVariantRepository(AbstractRepository):
    @abstractmethod
    async def get_by_id(
        self,
        variant_id: uuid.UUID,
    ) -> ProductVariant | None:
        raise NotImplementedError

    @abstractmethod
    async def get_by_product_id(
        self,
        product_id: uuid.UUID,
    ) -> list[ProductVariant]:
        raise NotImplementedError

    @abstractmethod
    async def get_by_product_ids(
        self,
        product_ids: list[uuid.UUID],
    ) -> list[ProductVariant]:
        raise NotImplementedError

    @abstractmethod
    async def get_by_sku(
        self,
        sku: str,
    ) -> ProductVariant | None:
        raise NotImplementedError
