import uuid
from abc import abstractmethod

from app.core.contracts.database.repository import AbstractRepository
from app.modules.catalog.models.product_attribute_option import (
    ProductAttributeOption,
)


class AbstractProductAttributeOptionRepository(AbstractRepository):
    @abstractmethod
    async def get_by_id(
        self,
        option_id: uuid.UUID,
    ) -> ProductAttributeOption | None:
        raise NotImplementedError

    @abstractmethod
    async def get_by_ids(
        self,
        option_ids: list[uuid.UUID],
    ) -> list[ProductAttributeOption]:
        raise NotImplementedError

    @abstractmethod
    async def get_by_attribute_id(
        self,
        attribute_id: uuid.UUID,
    ) -> list[ProductAttributeOption]:
        raise NotImplementedError

    @abstractmethod
    async def get_by_attribute_ids(
        self,
        attribute_ids: list[uuid.UUID],
    ) -> list[ProductAttributeOption]:
        raise NotImplementedError
