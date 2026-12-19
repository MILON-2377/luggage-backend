from sqlalchemy import ColumnElement, case, exists, func, or_, select
from sqlalchemy.orm import contains_eager, selectinload

from app.core.database.repositories.base import BaseRepository
from app.core.enums.record_status import RecordStatus
from app.modules.catalog.enums import ProductCategoryStatus
from app.modules.catalog.models.product import Product
from app.modules.catalog.models.product_attribute_value import ProductAttributeValue
from app.modules.catalog.models.product_attribute_value_option import (
    ProductAttributeValueOption,
)
from app.modules.catalog.models.product_category import ProductCategory
from app.modules.catalog.models.product_variant import ProductVariant
from app.modules.content.contracts.repositories.product_knowledge import (
    AbstractProductKnowledgeRepository,
)


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _visibility_conditions() -> list[ColumnElement[bool]]:
    return [
        Product.status == RecordStatus.PUBLISHED,
        Product.deleted_at.is_(None),
        ProductCategory.status == ProductCategoryStatus.ACTIVE,
        ProductCategory.deleted_at.is_(None),
    ]


class ProductKnowledgeRepository(
    BaseRepository[Product],
    AbstractProductKnowledgeRepository,
):
    async def search_published_products(
        self,
        term: str,
        limit: int,
    ) -> list[Product]:
        cleaned = term.strip()
        if not cleaned:
            return []

        escaped = _escape_like(cleaned)
        contains_pattern = f"%{escaped}%"
        prefix_pattern = f"{escaped}%"

        variant_match = exists().where(
            ProductVariant.product_id == Product.id,
            ProductVariant.deleted_at.is_(None),
            ProductVariant.status == RecordStatus.PUBLISHED,
            ProductVariant.sku.ilike(contains_pattern, escape="\\"),
        )

        rank = case(
            (func.lower(Product.product_code) == cleaned.lower(), 0),
            (Product.name.ilike(prefix_pattern, escape="\\"), 1),
            else_=2,
        )

        statement = (
            select(Product)
            .join(ProductCategory, ProductCategory.id == Product.category_id)
            .where(
                *_visibility_conditions(),
                or_(
                    Product.name.ilike(contains_pattern, escape="\\"),
                    Product.product_code.ilike(contains_pattern, escape="\\"),
                    Product.short_description.ilike(contains_pattern, escape="\\"),
                    ProductCategory.name.ilike(contains_pattern, escape="\\"),
                    variant_match,
                ),
            )
            .options(contains_eager(Product.category))
            .order_by(
                rank,
                Product.display_order.asc(),
                Product.name.asc(),
                Product.id.asc(),
            )
            .limit(limit)
        )

        result = await self.session.execute(statement)
        return list(result.scalars().all())

    async def get_published_product_by_code(
        self,
        product_code: str,
    ) -> Product | None:
        cleaned = product_code.strip()
        if not cleaned:
            return None

        statement = (
            select(Product)
            .join(ProductCategory, ProductCategory.id == Product.category_id)
            .where(
                *_visibility_conditions(),
                func.lower(Product.product_code) == cleaned.lower(),
            )
            .options(
                contains_eager(Product.category),
                selectinload(
                    Product.variants.and_(
                        ProductVariant.deleted_at.is_(None),
                        ProductVariant.status == RecordStatus.PUBLISHED,
                    )
                ),
                selectinload(Product.attribute_values).options(
                    selectinload(ProductAttributeValue.attribute),
                    selectinload(ProductAttributeValue.option),
                    selectinload(ProductAttributeValue.selected_options).selectinload(
                        ProductAttributeValueOption.option
                    ),
                ),
            )
        )

        result = await self.session.execute(statement)
        return result.scalar_one_or_none()