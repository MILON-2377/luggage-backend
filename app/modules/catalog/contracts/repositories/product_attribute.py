import uuid
from abc import abstractmethod

from app.core.contracts.database.repository import AbstractRepository
from app.modules.catalog.enums import AttributeDataType
from app.modules.catalog.models.product_attribute import ProductAttribute


class AbstractProductAttributeRepository(AbstractRepository):
    @abstractmethod
    async def get_by_id(
        self,
        attribute_id: uuid.UUID,
    ) -> ProductAttribute | None:
        raise NotImplementedError

    @abstractmethod
    async def get_by_ids(
        self,
        attribute_ids: list[uuid.UUID],
    ) -> list[ProductAttribute]:
        raise NotImplementedError

    @abstractmethod
    async def get_by_name(self, name: str) -> ProductAttribute | None:
        raise NotImplementedError

    @abstractmethod
    async def get_by_slug(self, slug: str) -> ProductAttribute | None:
        raise NotImplementedError

    @abstractmethod
    async def get_attribute_page(
        self,
        offset: int,
        limit: int,
        search: str | None = None,
        data_type: AttributeDataType | None = None,
    ) -> tuple[list[ProductAttribute], int]:
        raise NotImplementedError

    @abstractmethod
    async def get_by_id_with_options(
        self,
        attribute_id: uuid.UUID,
    ) -> ProductAttribute | None:
        raise NotImplementedError

    @abstractmethod
    async def get_attribute_usage(
        self,
        attribute_id: uuid.UUID,
        option_ids: list[uuid.UUID],
    ) -> tuple[int, set[uuid.UUID]]:
        raise NotImplementedError

    @abstractmethod
    async def delete(
        self,
        attribute: ProductAttribute,
    ) -> None:
        raise NotImplementedError

    @abstractmethod
    async def get_category_attribute_usage(
        self,
        attribute_id: uuid.UUID,
    ) -> int:
        raise NotImplementedError
