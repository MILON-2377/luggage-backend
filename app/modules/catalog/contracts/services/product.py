import uuid
from abc import ABC, abstractmethod

from app.modules.catalog.dtos.product import (
    CreateProductCommand,
    CreateProductResult,
    ListProductsQuery,
    ListProductsResult,
    ListPublicProductsQuery,
    ListPublicProductsResult,
    ProductDetailResult,
    ProductLifecycleCommand,
    ProductLifecycleItemResult,
    PublicProductDetailResult,
    UpdateProductCommand,
    UpdateProductResult,
)


class AbstractProductService(ABC):
    @abstractmethod
    async def create(
        self,
        payload: CreateProductCommand,
        *,
        created_by: uuid.UUID | None = None,
    ) -> CreateProductResult:
        raise NotImplementedError

    @abstractmethod
    async def update(
        self,
        command: UpdateProductCommand,
        *,
        updated_by: uuid.UUID | None = None,
    ) -> UpdateProductResult:
        raise NotImplementedError

    @abstractmethod
    async def list_products(
        self,
        query: ListProductsQuery,
    ) -> ListProductsResult:
        raise NotImplementedError

    @abstractmethod
    async def get_by_id(
        self,
        product_id: uuid.UUID,
    ) -> ProductDetailResult:
        raise NotImplementedError

    @abstractmethod
    async def list_public_products(
        self,
        query: ListPublicProductsQuery,
    ) -> ListPublicProductsResult:
        raise NotImplementedError

    @abstractmethod
    async def publish(
        self,
        product_id: uuid.UUID,
        *,
        updated_by: uuid.UUID | None = None,
    ) -> ProductDetailResult:
        raise NotImplementedError

    @abstractmethod
    async def unpublish(
        self,
        product_id: uuid.UUID,
        *,
        updated_by: uuid.UUID | None = None,
    ) -> ProductDetailResult:
        raise NotImplementedError

    @abstractmethod
    async def archive(
        self,
        product_id: uuid.UUID,
        *,
        updated_by: uuid.UUID | None = None,
    ) -> ProductDetailResult:
        raise NotImplementedError

    @abstractmethod
    async def restore(
        self,
        product_id: uuid.UUID,
        *,
        updated_by: uuid.UUID | None = None,
    ) -> ProductDetailResult:
        raise NotImplementedError

    @abstractmethod
    async def bulk_publish(
        self,
        command: ProductLifecycleCommand,
    ) -> tuple[ProductLifecycleItemResult, ...]:
        raise NotImplementedError

    @abstractmethod
    async def bulk_unpublish(
        self,
        command: ProductLifecycleCommand,
    ) -> tuple[ProductLifecycleItemResult, ...]:
        raise NotImplementedError

    @abstractmethod
    async def bulk_archive(
        self,
        command: ProductLifecycleCommand,
    ) -> tuple[ProductLifecycleItemResult, ...]:
        raise NotImplementedError

    @abstractmethod
    async def bulk_restore(
        self,
        command: ProductLifecycleCommand,
    ) -> tuple[ProductLifecycleItemResult, ...]:
        raise NotImplementedError

    @abstractmethod
    async def get_public_product(
        self,
        product_id: uuid.UUID,
    ) -> PublicProductDetailResult:
        raise NotImplementedError
