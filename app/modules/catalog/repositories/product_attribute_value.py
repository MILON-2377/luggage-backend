import uuid

from sqlalchemy import select
from sqlalchemy.orm import joinedload, selectinload

from app.core.database.repositories.base import BaseRepository
from app.modules.catalog.contracts.repositories.product_attribute_value import (
    AbstractProductAttributeValueRepository,
)
from app.modules.catalog.models.product_attribute_value import ProductAttributeValue
from app.modules.catalog.models.product_attribute_value_option import (
    ProductAttributeValueOption,
)


def _value_load_options():
    return (
        joinedload(ProductAttributeValue.attribute),
        joinedload(ProductAttributeValue.option),
        selectinload(ProductAttributeValue.selected_options).joinedload(
            ProductAttributeValueOption.option
        ),
    )


class ProductAttributeValueRepository(
    BaseRepository[ProductAttributeValue],
    AbstractProductAttributeValueRepository,
):
    async def get_by_id(
        self,
        value_id: uuid.UUID,
    ) -> ProductAttributeValue | None:
        statement = (
            select(ProductAttributeValue)
            .where(ProductAttributeValue.id == value_id)
            .options(*_value_load_options())
        )

        result = await self.session.execute(statement)
        return result.scalar_one_or_none()

    async def get_by_product_id(
        self,
        product_id: uuid.UUID,
    ) -> list[ProductAttributeValue]:
        statement = (
            select(ProductAttributeValue)
            .where(ProductAttributeValue.product_id == product_id)
            .options(*_value_load_options())
            .order_by(
                ProductAttributeValue.display_order,
                ProductAttributeValue.id,
            )
        )

        result = await self.session.execute(statement)
        return list(result.scalars().all())

    async def get_by_product_ids(
        self,
        product_ids: list[uuid.UUID],
    ) -> list[ProductAttributeValue]:
        unique_ids = list(dict.fromkeys(product_ids))
        if not unique_ids:
            return []

        statement = (
            select(ProductAttributeValue)
            .where(ProductAttributeValue.product_id.in_(unique_ids))
            .options(*_value_load_options())
            .order_by(
                ProductAttributeValue.product_id,
                ProductAttributeValue.display_order,
                ProductAttributeValue.id,
            )
        )

        result = await self.session.execute(statement)
        return list(result.scalars().all())
