import uuid
from abc import abstractmethod

from app.core.contracts.database.repository import AbstractRepository
from app.modules.catalog.models.product_attribute_value import ProductAttributeValue


class AbstractProductAttributeValueRepository(AbstractRepository):
    @abstractmethod
    async def get_by_id(
        self,
        value_id: uuid.UUID,
    ) -> ProductAttributeValue | None:
        raise NotImplementedError

    @abstractmethod
    async def get_by_product_id(
        self,
        product_id: uuid.UUID,
    ) -> list[ProductAttributeValue]:
        raise NotImplementedError

    @abstractmethod
    async def get_by_product_ids(
        self,
        product_ids: list[uuid.UUID],
    ) -> list[ProductAttributeValue]:
        raise NotImplementedError
