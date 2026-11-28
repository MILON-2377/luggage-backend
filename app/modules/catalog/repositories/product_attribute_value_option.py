import uuid

from sqlalchemy import select
from sqlalchemy.orm import joinedload

from app.core.database.repositories.base import BaseRepository
from app.modules.catalog.contracts.repositories.product_attribute_value_option import (
    AbstractProductAttributeValueOptionRepository,
)
from app.modules.catalog.models.product_attribute_value_option import (
    ProductAttributeValueOption,
)


class ProductAttributeValueOptionRepository(
    BaseRepository[ProductAttributeValueOption],
    AbstractProductAttributeValueOptionRepository,
):
    async def get_by_id(
        self,
        association_id: uuid.UUID,
    ) -> ProductAttributeValueOption | None:
        statement = (
            select(ProductAttributeValueOption)
            .where(ProductAttributeValueOption.id == association_id)
            .options(joinedload(ProductAttributeValueOption.option))
        )

        result = await self.session.execute(statement)
        return result.scalar_one_or_none()

    async def get_by_value_id(
        self,
        product_attribute_value_id: uuid.UUID,
    ) -> list[ProductAttributeValueOption]:
        statement = (
            select(ProductAttributeValueOption)
            .where(
                ProductAttributeValueOption.product_attribute_value_id
                == product_attribute_value_id
            )
            .options(joinedload(ProductAttributeValueOption.option))
            .order_by(
                ProductAttributeValueOption.created_at,
                ProductAttributeValueOption.id,
            )
        )

        result = await self.session.execute(statement)
        return list(result.scalars().all())

    async def get_by_value_ids(
        self,
        product_attribute_value_ids: list[uuid.UUID],
    ) -> list[ProductAttributeValueOption]:
        unique_ids = list(dict.fromkeys(product_attribute_value_ids))
        if not unique_ids:
            return []

        statement = (
            select(ProductAttributeValueOption)
            .where(
                ProductAttributeValueOption.product_attribute_value_id.in_(unique_ids)
            )
            .options(joinedload(ProductAttributeValueOption.option))
            .order_by(
                ProductAttributeValueOption.product_attribute_value_id,
                ProductAttributeValueOption.created_at,
                ProductAttributeValueOption.id,
            )
        )

        result = await self.session.execute(statement)
        return list(result.scalars().all())
