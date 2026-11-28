import uuid
from abc import abstractmethod

from app.core.contracts.database.repository import AbstractRepository
from app.modules.catalog.models.product_media import ProductMedia


class AbstractProductMediaRepository(AbstractRepository):
    @abstractmethod
    async def get_by_id(
        self,
        product_media_id: uuid.UUID,
    ) -> ProductMedia | None:
        raise NotImplementedError

    @abstractmethod
    async def get_by_product_id(
        self,
        product_id: uuid.UUID,
    ) -> list[ProductMedia]:
        raise NotImplementedError

    @abstractmethod
    async def get_by_product_ids(
        self,
        product_ids: list[uuid.UUID],
    ) -> list[ProductMedia]:
        raise NotImplementedError

    @abstractmethod
    async def get_by_media_asset_id(
        self,
        media_asset_id: uuid.UUID,
    ) -> ProductMedia | None:
        raise NotImplementedError
