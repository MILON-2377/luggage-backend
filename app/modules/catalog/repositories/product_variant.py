import uuid

from sqlalchemy import func, select

from app.core.database.repositories.base import BaseRepository
from app.modules.catalog.contracts.repositories.product_variant import (
    AbstractProductVariantRepository,
)
from app.modules.catalog.models.product_variant import ProductVariant


class ProductVariantRepository(
    BaseRepository[ProductVariant],
    AbstractProductVariantRepository,
):
    async def get_by_id(
        self,
        variant_id: uuid.UUID,
    ) -> ProductVariant | None:
        statement = select(ProductVariant).where(
            ProductVariant.id == variant_id,
            ProductVariant.deleted_at.is_(None),
        )

        result = await self.session.execute(statement)
        return result.scalar_one_or_none()

    async def get_by_product_id(
        self,
        product_id: uuid.UUID,
    ) -> list[ProductVariant]:
        statement = (
            select(ProductVariant)
            .where(
                ProductVariant.product_id == product_id,
                ProductVariant.deleted_at.is_(None),
            )
            .order_by(
                ProductVariant.display_order,
                ProductVariant.id,
            )
        )

        result = await self.session.execute(statement)
        return list(result.scalars().all())

    async def get_by_product_ids(
        self,
        product_ids: list[uuid.UUID],
    ) -> list[ProductVariant]:
        unique_ids = list(dict.fromkeys(product_ids))
        if not unique_ids:
            return []

        statement = (
            select(ProductVariant)
            .where(
                ProductVariant.product_id.in_(unique_ids),
                ProductVariant.deleted_at.is_(None),
            )
            .order_by(
                ProductVariant.product_id,
                ProductVariant.display_order,
                ProductVariant.id,
            )
        )

        result = await self.session.execute(statement)
        return list(result.scalars().all())

    async def get_by_sku(
        self,
        sku: str,
    ) -> ProductVariant | None:
        statement = (
            select(ProductVariant)
            .where(
                func.lower(ProductVariant.sku) == sku.strip().lower(),
                ProductVariant.deleted_at.is_(None),
            )
            .limit(1)
        )

        result = await self.session.execute(statement)
        return result.scalars().first()
