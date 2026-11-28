import uuid

from sqlalchemy import select

from app.core.database.repositories.base import BaseRepository
from app.modules.catalog.contracts.repositories.product_attribute_option import (
    AbstractProductAttributeOptionRepository,
)
from app.modules.catalog.models.product_attribute_option import (
    ProductAttributeOption,
)


class ProductAttributeOptionRepository(
    BaseRepository[ProductAttributeOption],
    AbstractProductAttributeOptionRepository,
):
    async def get_by_id(
        self,
        option_id: uuid.UUID,
    ) -> ProductAttributeOption | None:
        statement = select(ProductAttributeOption).where(
            ProductAttributeOption.id == option_id,
        )

        result = await self.session.execute(statement)
        return result.scalar_one_or_none()

    async def get_by_ids(
        self,
        option_ids: list[uuid.UUID],
    ) -> list[ProductAttributeOption]:
        unique_ids = list(dict.fromkeys(option_ids))
        if not unique_ids:
            return []

        statement = (
            select(ProductAttributeOption)
            .where(ProductAttributeOption.id.in_(unique_ids))
            .order_by(
                ProductAttributeOption.display_order,
                ProductAttributeOption.id,
            )
        )

        result = await self.session.execute(statement)
        return list(result.scalars().all())

    async def get_by_attribute_id(
        self,
        attribute_id: uuid.UUID,
    ) -> list[ProductAttributeOption]:
        statement = (
            select(ProductAttributeOption)
            .where(ProductAttributeOption.attribute_id == attribute_id)
            .order_by(
                ProductAttributeOption.display_order,
                ProductAttributeOption.id,
            )
        )

        result = await self.session.execute(statement)
        return list(result.scalars().all())

    async def get_by_attribute_ids(
        self,
        attribute_ids: list[uuid.UUID],
    ) -> list[ProductAttributeOption]:
        unique_ids = list(dict.fromkeys(attribute_ids))
        if not unique_ids:
            return []

        statement = (
            select(ProductAttributeOption)
            .where(ProductAttributeOption.attribute_id.in_(unique_ids))
            .order_by(
                ProductAttributeOption.attribute_id,
                ProductAttributeOption.display_order,
                ProductAttributeOption.id,
            )
        )

        result = await self.session.execute(statement)
        return list(result.scalars().all())
