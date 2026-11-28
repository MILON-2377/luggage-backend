import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.orm import selectinload

from app.core.database.repositories.base import BaseRepository
from app.modules.catalog.contracts.repositories.product_attribute import (
    AbstractProductAttributeRepository,
)
from app.modules.catalog.enums import AttributeDataType
from app.modules.catalog.models.category_attribute import CategoryAttribute
from app.modules.catalog.models.product_attribute import ProductAttribute
from app.modules.catalog.models.product_attribute_value import (
    ProductAttributeValue,
)
from app.modules.catalog.models.product_attribute_value_option import (
    ProductAttributeValueOption,
)


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class ProductAttributeRepository(
    BaseRepository[ProductAttribute],
    AbstractProductAttributeRepository,
):
    async def get_by_id(
        self,
        attribute_id: uuid.UUID,
    ) -> ProductAttribute | None:
        statement = select(ProductAttribute).where(
            ProductAttribute.id == attribute_id,
        )

        result = await self.session.execute(statement)
        return result.scalar_one_or_none()

    async def get_by_ids(
        self,
        attribute_ids: list[uuid.UUID],
    ) -> list[ProductAttribute]:
        if not attribute_ids:
            return []

        statement = select(ProductAttribute).where(
            ProductAttribute.id.in_(attribute_ids),
        )

        result = await self.session.execute(statement)
        return list(result.scalars().all())

    async def get_by_name(self, name: str) -> ProductAttribute | None:

        statement = select(ProductAttribute).where(
            func.lower(ProductAttribute.name) == name.strip().lower(),
        )

        result = await self.session.execute(statement)

        return result.scalar_one_or_none()

    async def get_by_slug(self, slug: str) -> ProductAttribute | None:

        statement = select(ProductAttribute).where(
            ProductAttribute.slug == slug.strip().lower(),
        )

        result = await self.session.execute(statement)

        return result.scalar_one_or_none()

    async def get_attribute_page(
        self,
        offset: int,
        limit: int,
        search: str | None = None,
        data_type: AttributeDataType | None = None,
    ) -> tuple[list[ProductAttribute], int]:
        filters = []

        normalized_search = search.strip() if search else ""

        if normalized_search:
            search_pattern = f"%{_escape_like(normalized_search)}%"
            filters.append(
                or_(
                    ProductAttribute.name.ilike(search_pattern, escape="\\"),
                    ProductAttribute.slug.ilike(search_pattern, escape="\\"),
                )
            )

        if data_type is not None:
            filters.append(ProductAttribute.data_type == data_type)

        count_statement = (
            select(func.count()).select_from(ProductAttribute).where(*filters)
        )

        total_result = await self.session.execute(count_statement)
        total_items = total_result.scalar_one()

        if total_items == 0 or offset >= total_items:
            return [], total_items

        statement = (
            select(ProductAttribute)
            .where(*filters)
            .order_by(
                ProductAttribute.name,
                ProductAttribute.id,
            )
            .offset(offset)
            .limit(limit)
        )

        result = await self.session.execute(statement)

        return list(result.scalars().all()), total_items

    async def get_by_id_with_options(
        self,
        attribute_id: uuid.UUID,
    ) -> ProductAttribute | None:
        statement = (
            select(ProductAttribute)
            .options(selectinload(ProductAttribute.options))
            .where(ProductAttribute.id == attribute_id)
        )

        result = await self.session.execute(statement)
        return result.scalar_one_or_none()

    async def get_attribute_usage(
        self,
        attribute_id: uuid.UUID,
        option_ids: list[uuid.UUID],
    ) -> tuple[int, set[uuid.UUID]]:
        usage_statement = (
            select(func.count())
            .select_from(ProductAttributeValue)
            .where(
                ProductAttributeValue.attribute_id == attribute_id,
            )
        )

        usage_result = await self.session.execute(usage_statement)
        usage_count = usage_result.scalar_one()

        referenced_option_ids: set[uuid.UUID] = set()

        if option_ids:
            direct_statement = select(
                ProductAttributeValue.option_id,
            ).where(
                ProductAttributeValue.option_id.in_(option_ids),
            )

            direct_result = await self.session.execute(direct_statement)
            referenced_option_ids.update(direct_result.scalars().all())

            selected_statement = select(
                ProductAttributeValueOption.option_id,
            ).where(
                ProductAttributeValueOption.option_id.in_(option_ids),
            )

            selected_result = await self.session.execute(selected_statement)
            referenced_option_ids.update(selected_result.scalars().all())

        return usage_count, referenced_option_ids

    async def delete(
        self,
        attribute: ProductAttribute,
    ) -> None:
        await self.session.delete(attribute)

    async def get_category_attribute_usage(
        self,
        attribute_id: uuid.UUID,
    ) -> int:
        statement = (
            select(func.count())
            .select_from(CategoryAttribute)
            .where(CategoryAttribute.attribute_id == attribute_id)
        )
        result = await self.session.execute(statement)
        return result.scalar_one()
