import uuid
from abc import abstractmethod

from app.core.contracts.services.service import AbstractService
from app.modules.catalog.dtos.product_attribute import (
    CreateProductAttributeCommand,
    CreateProductAttributeResult,
    GetProductAttributeResult,
    ListProductAttributesResult,
    UpdateProductAttributeCommand,
    UpdateProductAttributeResult,
)
from app.modules.catalog.enums import AttributeDataType


class AbstractProductAttributeService(AbstractService):
    @abstractmethod
    async def create(
        self,
        command: CreateProductAttributeCommand,
    ) -> CreateProductAttributeResult:
        raise NotImplementedError

    @abstractmethod
    async def list(
        self,
        offset: int,
        limit: int,
        search: str | None = None,
        data_type: AttributeDataType | None = None,
    ) -> ListProductAttributesResult:
        raise NotImplementedError

    @abstractmethod
    async def update(
        self,
        command: UpdateProductAttributeCommand,
    ) -> UpdateProductAttributeResult:
        raise NotImplementedError

    @abstractmethod
    async def get(
        self,
        attribute_id: uuid.UUID,
    ) -> GetProductAttributeResult:
        raise NotImplementedError

    @abstractmethod
    async def delete(
        self,
        attribute_id: uuid.UUID,
    ) -> None:
        raise NotImplementedError
