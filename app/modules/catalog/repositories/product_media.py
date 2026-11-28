import uuid

from sqlalchemy import select
from sqlalchemy.orm import joinedload

from app.core.database.repositories.base import BaseRepository
from app.modules.catalog.contracts.repositories.product_media import (
    AbstractProductMediaRepository,
)
from app.modules.catalog.models.product_media import ProductMedia


class ProductMediaRepository(
    BaseRepository[ProductMedia],
    AbstractProductMediaRepository,
):
    async def get_by_id(
        self,
        product_media_id: uuid.UUID,
    ) -> ProductMedia | None:
        statement = (
            select(ProductMedia)
            .where(ProductMedia.id == product_media_id)
            .options(joinedload(ProductMedia.media_asset))
        )

        result = await self.session.execute(statement)
        return result.scalar_one_or_none()

    async def get_by_product_id(
        self,
        product_id: uuid.UUID,
    ) -> list[ProductMedia]:
        statement = (
            select(ProductMedia)
            .where(ProductMedia.product_id == product_id)
            .options(joinedload(ProductMedia.media_asset))
            .order_by(
                ProductMedia.media_role,
                ProductMedia.display_order,
                ProductMedia.id,
            )
        )

        result = await self.session.execute(statement)
        return list(result.scalars().all())

    async def get_by_product_ids(
        self,
        product_ids: list[uuid.UUID],
    ) -> list[ProductMedia]:
        unique_ids = list(dict.fromkeys(product_ids))
        if not unique_ids:
            return []

        statement = (
            select(ProductMedia)
            .where(ProductMedia.product_id.in_(unique_ids))
            .options(joinedload(ProductMedia.media_asset))
            .order_by(
                ProductMedia.product_id,
                ProductMedia.media_role,
                ProductMedia.display_order,
                ProductMedia.id,
            )
        )

        result = await self.session.execute(statement)
        return list(result.scalars().all())

    async def get_by_media_asset_id(
        self,
        media_asset_id: uuid.UUID,
    ) -> ProductMedia | None:
        statement = (
            select(ProductMedia)
            .where(ProductMedia.media_asset_id == media_asset_id)
            .options(joinedload(ProductMedia.product))
            .order_by(ProductMedia.id)
            .limit(1)
        )

        result = await self.session.execute(statement)
        return result.scalars().first()
