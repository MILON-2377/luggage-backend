import uuid

from sqlalchemy import func, literal, or_, select, tuple_
from sqlalchemy.orm import contains_eager, joinedload, selectinload

from app.core.database.repositories.base import BaseRepository
from app.core.enums.record_status import RecordStatus
from app.core.pagination.cursor import CursorPayload
from app.modules.catalog.contracts.repositories.product import (
    AbstractProductRepository,
)
from app.modules.catalog.dtos.product import (
    ListProductsQuery,
    ListPublicProductsQuery,
)
from app.modules.catalog.enums import (
    ProductCategoryStatus,
    ProductMediaRole,
    ProductSortField,
    SortDirection,
)
from app.modules.catalog.models.product import Product
from app.modules.catalog.models.product_attribute_value import ProductAttributeValue
from app.modules.catalog.models.product_attribute_value_option import (
    ProductAttributeValueOption,
)
from app.modules.catalog.models.product_category import ProductCategory
from app.modules.catalog.models.product_media import ProductMedia
from app.modules.catalog.models.product_variant import ProductVariant
from app.modules.catalog.repositories.public_product_sort import (
    PUBLIC_PRODUCT_SORTS,
)
from app.modules.media.enums import (
    MediaFileRole,
    MediaStatus,
    StorageLocationStatus,
)
from app.modules.media.models import MediaStorageLocation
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


_SORT_COLUMNS = {
    ProductSortField.DISPLAY_ORDER: Product.display_order,
    ProductSortField.CREATED_AT: Product.created_at,
    ProductSortField.UPDATED_AT: Product.updated_at,
    ProductSortField.NAME: func.lower(Product.name),
}


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _primary_media_load_options():
    return (
        selectinload(
            Product.media.and_(ProductMedia.media_role == ProductMediaRole.PRIMARY),
        )
        .joinedload(ProductMedia.media_asset)
        .selectinload(MediaAsset.files)
        .selectinload(MediaFile.storage_locations),
    )


def _admin_detail_load_options():
    return (
        joinedload(Product.category),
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
        selectinload(Product.media)
        .joinedload(ProductMedia.media_asset)
        .selectinload(
            MediaAsset.files.and_(
                MediaFile.file_role == MediaFileRole.ORIGINAL,
            ),
        )
        .selectinload(
            MediaFile.storage_locations.and_(
                MediaStorageLocation.is_primary.is_(True),
                MediaStorageLocation.status == StorageLocationStatus.READY,
            ),
        ),
    )


def _public_primary_media_load_options():
    return (
        selectinload(
            Product.media.and_(ProductMedia.media_role == ProductMediaRole.PRIMARY),
        )
        .joinedload(
            ProductMedia.media_asset.and_(MediaAsset.status == MediaStatus.READY),
        )
        .selectinload(
            MediaAsset.files.and_(MediaFile.file_role == MediaFileRole.ORIGINAL),
        )
        .selectinload(
            MediaFile.storage_locations.and_(
                MediaStorageLocation.is_primary.is_(True),
                MediaStorageLocation.status == StorageLocationStatus.READY,
            ),
        ),
    )


def _public_detail_load_options():
    return (
        contains_eager(Product.category),
        selectinload(Product.attribute_values).options(
            joinedload(ProductAttributeValue.attribute),
            joinedload(ProductAttributeValue.option),
            selectinload(ProductAttributeValue.selected_options).joinedload(
                ProductAttributeValueOption.option
            ),
        ),
        selectinload(
            Product.variants.and_(
                ProductVariant.deleted_at.is_(None),
                ProductVariant.status == RecordStatus.PUBLISHED,
            ),
        ),
        selectinload(Product.media)
        .joinedload(
            ProductMedia.media_asset.and_(MediaAsset.status == MediaStatus.READY),
        )
        .selectinload(
            MediaAsset.files.and_(MediaFile.file_role == MediaFileRole.ORIGINAL),
        )
        .selectinload(
            MediaFile.storage_locations.and_(
                MediaStorageLocation.is_primary.is_(True),
                MediaStorageLocation.status == StorageLocationStatus.READY,
            ),
        ),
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

    async def get_active_variants(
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

    def add_variant(self, variant: ProductVariant) -> None:
        self.session.add(variant)

    async def get_attribute_values(
        self,
        product_id: uuid.UUID,
    ) -> list[ProductAttributeValue]:
        statement = (
            select(ProductAttributeValue)
            .where(ProductAttributeValue.product_id == product_id)
            .options(selectinload(ProductAttributeValue.selected_options))
            .order_by(
                ProductAttributeValue.display_order,
                ProductAttributeValue.id,
            )
        )

        result = await self.session.execute(statement)
        return list(result.scalars().all())

    def add_attribute_value(self, attribute_value: ProductAttributeValue) -> None:
        self.session.add(attribute_value)

    async def delete_attribute_value(
        self,
        attribute_value: ProductAttributeValue,
    ) -> None:
        await self.session.delete(attribute_value)

    async def get_media(
        self,
        product_id: uuid.UUID,
    ) -> list[ProductMedia]:
        statement = (
            select(ProductMedia)
            .where(ProductMedia.product_id == product_id)
            .order_by(
                ProductMedia.media_role,
                ProductMedia.display_order,
                ProductMedia.id,
            )
        )

        result = await self.session.execute(statement)
        return list(result.scalars().all())

    def add_media(self, media: ProductMedia) -> None:
        self.session.add(media)

    async def delete_media(self, media: ProductMedia) -> None:
        await self.session.delete(media)

    async def get_by_id_for_update(
        self,
        product_id: uuid.UUID,
    ) -> Product | None:
        statement = (
            select(Product)
            .where(
                Product.id == product_id,
                Product.deleted_at.is_(None),
            )
            .with_for_update()
        )

        result = await self.session.execute(statement)
        return result.scalar_one_or_none()

    async def get_admin_page(
        self,
        query: ListProductsQuery,
    ) -> tuple[list[Product], int]:
        filters = [Product.deleted_at.is_(None)]

        search = query.search.strip() if query.search else ""
        if search:
            pattern = f"%{_escape_like(search)}%"
            filters.append(
                or_(
                    Product.name.ilike(pattern, escape="\\"),
                    Product.product_code.ilike(pattern, escape="\\"),
                    Product.slug.ilike(pattern, escape="\\"),
                )
            )

        if query.status is not None:
            filters.append(Product.status == query.status)

        if query.is_featured is not None:
            filters.append(Product.is_featured.is_(query.is_featured))

        if query.category_id is not None:
            if query.include_subcategories:
                category_tree = (
                    select(ProductCategory.id.label("id"))
                    .where(
                        ProductCategory.id == query.category_id,
                        ProductCategory.deleted_at.is_(None),
                    )
                    .cte("product_filter_category_tree", recursive=True)
                )
                category_tree = category_tree.union(
                    select(ProductCategory.id.label("id"))
                    .join(
                        category_tree,
                        ProductCategory.parent_id == category_tree.c.id,
                    )
                    .where(ProductCategory.deleted_at.is_(None))
                )
                filters.append(
                    Product.category_id.in_(select(category_tree.c.id)),
                )
            else:
                filters.append(Product.category_id == query.category_id)

        count_statement = select(func.count()).select_from(Product).where(*filters)
        total_items = (await self.session.execute(count_statement)).scalar_one()

        offset = (query.page - 1) * query.page_size
        if total_items == 0 or offset >= total_items:
            return [], total_items

        sort_column = _SORT_COLUMNS[query.sort_by]
        order = (
            sort_column.desc()
            if query.sort_direction == SortDirection.DESC
            else sort_column.asc()
        )

        statement = (
            select(Product)
            .where(*filters)
            .options(
                joinedload(Product.category),
                *_primary_media_load_options(),
            )
            .order_by(order, Product.id)
            .offset(offset)
            .limit(query.page_size)
        )

        result = await self.session.execute(statement)
        return list(result.scalars().all()), total_items

    async def get_admin_detail(
        self,
        product_id: uuid.UUID,
    ) -> Product | None:
        statement = (
            select(Product)
            .where(
                Product.id == product_id,
                Product.deleted_at.is_(None),
            )
            .options(*_admin_detail_load_options())
        )

        result = await self.session.execute(statement)
        return result.unique().scalar_one_or_none()

    async def get_public_detail(
        self,
        product_id: uuid.UUID,
    ) -> Product | None:
        statement = (
            select(Product)
            .join(ProductCategory, ProductCategory.id == Product.category_id)
            .where(
                Product.id == product_id,
                Product.status == RecordStatus.PUBLISHED,
                Product.deleted_at.is_(None),
                ProductCategory.status == ProductCategoryStatus.ACTIVE,
                ProductCategory.deleted_at.is_(None),
            )
            .options(*_public_detail_load_options())
        )

        result = await self.session.execute(statement)
        return result.unique().scalar_one_or_none()

    async def get_public_page(
        self,
        query: ListPublicProductsQuery,
        cursor: CursorPayload | None,
    ) -> list[Product]:
        spec = PUBLIC_PRODUCT_SORTS[query.sort]

        filters = [
            Product.status == RecordStatus.PUBLISHED,
            Product.deleted_at.is_(None),
            ProductCategory.status == ProductCategoryStatus.ACTIVE,
            ProductCategory.deleted_at.is_(None),
        ]

        search = query.search.strip() if query.search else ""
        if search:
            pattern = f"%{_escape_like(search)}%"
            filters.append(
                or_(
                    Product.name.ilike(pattern, escape="\\"),
                    Product.short_description.ilike(pattern, escape="\\"),
                    Product.slug.ilike(pattern, escape="\\"),
                )
            )

        if query.is_featured is not None:
            filters.append(Product.is_featured.is_(query.is_featured))

        if spec.requires_price:
            filters.append(Product.starting_price.is_not(None))

        if query.currency is not None:
            filters.append(Product.currency == query.currency)

        if query.min_price is not None:
            filters.append(Product.starting_price >= query.min_price)

        if query.max_price is not None:
            filters.append(Product.starting_price <= query.max_price)

        if query.category_id is not None:
            if query.include_subcategories:
                category_tree = (
                    select(ProductCategory.id.label("id"))
                    .where(
                        ProductCategory.id == query.category_id,
                        ProductCategory.status == ProductCategoryStatus.ACTIVE,
                        ProductCategory.deleted_at.is_(None),
                    )
                    .cte("public_product_filter_category_tree", recursive=True)
                )
                category_tree = category_tree.union(
                    select(ProductCategory.id.label("id"))
                    .join(
                        category_tree,
                        ProductCategory.parent_id == category_tree.c.id,
                    )
                    .where(
                        ProductCategory.status == ProductCategoryStatus.ACTIVE,
                        ProductCategory.deleted_at.is_(None),
                    )
                )
                filters.append(
                    Product.category_id.in_(select(category_tree.c.id)),
                )
            else:
                filters.append(Product.category_id == query.category_id)

        if cursor is not None:
            position = tuple_(spec.column, Product.id)
            anchor = tuple_(
                spec.bind_key(spec.parse_key(cursor.key)),
                literal(cursor.id, Product.id.type),
            )
            filters.append(position < anchor if spec.descending else position > anchor)

        order_by = (
            (spec.column.desc(), Product.id.desc())
            if spec.descending
            else (spec.column.asc(), Product.id.asc())
        )

        statement = (
            select(Product)
            .join(ProductCategory, ProductCategory.id == Product.category_id)
            .where(*filters)
            .options(
                contains_eager(Product.category),
                *_public_primary_media_load_options(),
            )
            .order_by(*order_by)
            .limit(query.limit + 1)
        )

        result = await self.session.execute(statement)
        return list(result.scalars().all())
