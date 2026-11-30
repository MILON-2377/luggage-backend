import uuid
from abc import abstractmethod

from app.core.contracts.database.repository import AbstractRepository
from app.core.pagination.cursor import CursorPayload
from app.modules.catalog.dtos.product import (
    ListProductsQuery,
)
from app.modules.catalog.models.product import Product
from app.modules.catalog.models.product_attribute_value import ProductAttributeValue
from app.modules.catalog.models.product_media import ProductMedia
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

    @abstractmethod
    async def get_active_variants(
        self,
        product_id: uuid.UUID,
    ) -> list[ProductVariant]:
        raise NotImplementedError

    @abstractmethod
    def add_variant(self, variant: ProductVariant) -> None:
        raise NotImplementedError

    @abstractmethod
    async def get_attribute_values(
        self,
        product_id: uuid.UUID,
    ) -> list[ProductAttributeValue]:
        raise NotImplementedError

    @abstractmethod
    def add_attribute_value(self, attribute_value: ProductAttributeValue) -> None:
        raise NotImplementedError

    @abstractmethod
    async def delete_attribute_value(
        self,
        attribute_value: ProductAttributeValue,
    ) -> None:
        raise NotImplementedError

    @abstractmethod
    async def get_media(
        self,
        product_id: uuid.UUID,
    ) -> list[ProductMedia]:
        raise NotImplementedError

    @abstractmethod
    def add_media(self, media: ProductMedia) -> None:
        raise NotImplementedError

    @abstractmethod
    async def delete_media(self, media: ProductMedia) -> None:
        raise NotImplementedError

    @abstractmethod
    async def get_by_id_for_update(
        self,
        product_id: uuid.UUID,
    ) -> Product | None:
        raise NotImplementedError

    @abstractmethod
    async def get_admin_page(
        self,
        query: ListProductsQuery,
    ) -> tuple[list[Product], int]:
        raise NotImplementedError

    # @abstractmethod
    # async def get_public_page(
    #     self,
    #     query: ListPublicProductsQuery,
    #     cursor: CursorPayload | None,
    # ) -> list[Product]:
    #     raise NotImplementedError

    @abstractmethod
    async def get_admin_detail(
        self,
        product_id: uuid.UUID,
    ) -> Product | None:
        raise NotImplementedError
