import uuid
from abc import abstractmethod

from app.core.contracts.database.repository import AbstractRepository
from app.modules.catalog.models.product_attribute_value_option import (
    ProductAttributeValueOption,
)


class AbstractProductAttributeValueOptionRepository(AbstractRepository):
    @abstractmethod
    async def get_by_id(
        self,
        association_id: uuid.UUID,
    ) -> ProductAttributeValueOption | None:
        raise NotImplementedError

    @abstractmethod
    async def get_by_value_id(
        self,
        product_attribute_value_id: uuid.UUID,
    ) -> list[ProductAttributeValueOption]:
        raise NotImplementedError

    @abstractmethod
    async def get_by_value_ids(
        self,
        product_attribute_value_ids: list[uuid.UUID],
    ) -> list[ProductAttributeValueOption]:
        raise NotImplementedError