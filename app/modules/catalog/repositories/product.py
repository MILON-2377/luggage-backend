import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import joinedload, selectinload

from app.core.database.repositories.base import BaseRepository
from app.modules.catalog.contracts.repositories.product import (
    AbstractProductRepository,
)
from app.modules.catalog.models.product import Product
from app.modules.catalog.models.product_attribute_value import ProductAttributeValue
from app.modules.catalog.models.product_attribute_value_option import (
    ProductAttributeValueOption,
)
from app.modules.catalog.models.product_media import ProductMedia
from app.modules.catalog.models.product_variant import ProductVariant
from app.modules.media.models.media_asset import MediaAsset
from app.modules.media.models.media_file import MediaFile


def _product_media_load_options():
    return (
        selectinload(Product.media)
        .joinedload(ProductMedia.media_asset)
        .selectinload(MediaAsset.files)
        .selectinload(MediaFile.storage_locations),
    )


def _product_details_load_options():
    return (
        selectinload(Product.attribute_values).options(
            joinedload(ProductAttributeValue.attribute),
            joinedload(ProductAttributeValue.option),
            selectinload(ProductAttributeValue.selected_options).joinedload(
                ProductAttributeValueOption.option
            ),
        ),
        selectinload(
            Product.variants.and_(ProductVariant.deleted_at.is_(None)),
        ),
        *_product_media_load_options(),
    )


class ProductRepository(
    BaseRepository[Product],
    AbstractProductRepository,
):
    async def get_by_id(
        self,
        product_id: uuid.UUID,
    ) -> Product | None:
        statement = select(Product).where(
            Product.id == product_id,
            Product.deleted_at.is_(None),
        )

        result = await self.session.execute(statement)
        return result.scalar_one_or_none()

    async def get_by_id_with_details(
        self,
        product_id: uuid.UUID,
    ) -> Product | None:
        statement = (
            select(Product)
            .where(
                Product.id == product_id,
                Product.deleted_at.is_(None),
            )
            .options(
                joinedload(Product.category),
                *_product_details_load_options(),
            )
        )

        result = await self.session.execute(statement)
        return result.unique().scalar_one_or_none()

    async def get_by_product_code(
        self,
        product_code: str,
    ) -> Product | None:
        statement = (
            select(Product)
            .where(
                func.lower(Product.product_code) == product_code.strip().lower(),
                Product.deleted_at.is_(None),
            )
            .limit(1)
        )

        result = await self.session.execute(statement)
        return result.scalars().first()

    async def get_by_slug(
        self,
        slug: str,
    ) -> Product | None:
        statement = (
            select(Product)
            .where(
                Product.slug == slug,
                Product.deleted_at.is_(None),
            )
            .limit(1)
        )

        result = await self.session.execute(statement)
        return result.scalars().first()

    async def get_variants_by_skus(
        self,
        skus: list[str],
    ) -> list[ProductVariant]:
        normalized = list(dict.fromkeys(sku.strip().lower() for sku in skus))
        if not normalized:
            return []

        statement = select(ProductVariant).where(
            func.lower(ProductVariant.sku).in_(normalized),
            ProductVariant.deleted_at.is_(None),
        )

        result = await self.session.execute(statement)
        return list(result.scalars().all())

    async def get_by_product_code_excluding(
        self,
        product_code: str,
        exclude_product_id: uuid.UUID,
    ) -> Product | None:
        statement = (
            select(Product)
            .where(
                func.lower(Product.product_code) == product_code.strip().lower(),
                Product.id != exclude_product_id,
                Product.deleted_at.is_(None),
            )
            .limit(1)
        )

        result = await self.session.execute(statement)
        return result.scalars().first()
