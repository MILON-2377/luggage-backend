import re
import uuid
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from decimal import Decimal

import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums.record_status import RecordStatus
from app.integrations.redis.client import redis_manager
from app.modules.catalog.enums import ProductCategoryStatus, ProductMediaRole
from app.modules.catalog.models.product import Product
from app.modules.catalog.models.product_category import ProductCategory
from app.modules.catalog.models.product_media import ProductMedia
from app.modules.media.enums import (
    MediaFileRole,
    MediaStatus,
    MediaType,
    StorageLocationStatus,
    StorageProvider,
)
from app.modules.media.models.media_asset import MediaAsset
from app.modules.media.models.media_file import MediaFile
from app.modules.media.models.media_storage_location import MediaStorageLocation

PUBLIC_PRODUCTS_URL = "/api/v1/public/products"

ProductFactory = Callable[..., Awaitable[Product]]
ImageFactory = Callable[..., Awaitable[str]]


def _slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-") or "item"


@pytest_asyncio.fixture(autouse=True)
async def reset_public_rate_limit() -> None:
    client = redis_manager.client
    keys = [key async for key in client.scan_iter(match="*public_api*")]

    if keys:
        await client.delete(*keys)


async def _create_category(
    db_session: AsyncSession,
    name: str,
    *,
    parent_id: uuid.UUID | None = None,
    status: ProductCategoryStatus = ProductCategoryStatus.ACTIVE,
) -> ProductCategory:
    category = ProductCategory(
        id=uuid.uuid4(),
        parent_id=parent_id,
        name=name,
        slug=f"{_slugify(name)}-{uuid.uuid4().hex[:8]}",
        status=status,
    )
    db_session.add(category)
    await db_session.commit()
    return category


@pytest_asyncio.fixture
async def active_category(db_session: AsyncSession) -> ProductCategory:
    return await _create_category(db_session, "Backpacks")


@pytest_asyncio.fixture
async def child_category(
    db_session: AsyncSession,
    active_category: ProductCategory,
) -> ProductCategory:
    return await _create_category(
        db_session,
        "Laptop Backpacks",
        parent_id=active_category.id,
    )


@pytest_asyncio.fixture
async def inactive_child_category(
    db_session: AsyncSession,
    active_category: ProductCategory,
) -> ProductCategory:
    return await _create_category(
        db_session,
        "Retired Backpacks",
        parent_id=active_category.id,
        status=ProductCategoryStatus.DRAFT,
    )


@pytest_asyncio.fixture
async def other_category(db_session: AsyncSession) -> ProductCategory:
    return await _create_category(db_session, "Suitcases")


@pytest_asyncio.fixture
async def inactive_category(db_session: AsyncSession) -> ProductCategory:
    return await _create_category(
        db_session,
        "Hidden Collection",
        status=ProductCategoryStatus.DRAFT,
    )


@pytest_asyncio.fixture
async def make_product(db_session: AsyncSession) -> ProductFactory:
    async def factory(
        category: ProductCategory,
        *,
        name: str | None = None,
        status: RecordStatus = RecordStatus.PUBLISHED,
        published_at: datetime | None = None,
        display_order: int = 0,
        is_featured: bool = False,
        starting_price: Decimal | None = None,
        currency: str | None = None,
        short_description: str | None = None,
        deleted_at: datetime | None = None,
    ) -> Product:
        suffix = uuid.uuid4().hex[:8]
        product_name = name or f"Product {suffix}"

        if status == RecordStatus.PUBLISHED and published_at is None:
            published_at = datetime.now(UTC)

        product = Product(
            id=uuid.uuid4(),
            category_id=category.id,
            product_code=f"PC-{suffix.upper()}",
            name=product_name,
            slug=f"{_slugify(product_name)}-{suffix}",
            short_description=short_description,
            starting_price=starting_price,
            currency=currency,
            minimum_order_quantity=1,
            status=status,
            is_featured=is_featured,
            display_order=display_order,
            published_at=published_at,
            deleted_at=deleted_at,
        )
        db_session.add(product)
        await db_session.commit()
        return product

    return factory


@pytest_asyncio.fixture
async def attach_primary_image(db_session: AsyncSession) -> ImageFactory:
    async def factory(
        product: Product,
        *,
        asset_status: MediaStatus = MediaStatus.READY,
        file_role: MediaFileRole = MediaFileRole.ORIGINAL,
        location_ready: bool = True,
        media_role: ProductMediaRole = ProductMediaRole.PRIMARY,
    ) -> str:
        suffix = uuid.uuid4().hex
        url = f"https://cdn.test/{suffix}.jpg"

        asset = MediaAsset(
            id=uuid.uuid4(),
            original_filename="bag.jpg",
            media_type=next(iter(MediaType)),
            status=asset_status,
        )
        db_session.add(asset)
        await db_session.flush()

        media_file = MediaFile(
            id=uuid.uuid4(),
            media_asset_id=asset.id,
            file_role=file_role,
            file_format="jpg",
            mime_type="image/jpeg",
            file_size=1024,
            width=800,
            height=600,
        )
        db_session.add(media_file)
        await db_session.flush()

        db_session.add(
            MediaStorageLocation(
                id=uuid.uuid4(),
                media_file_id=media_file.id,
                storage_provider=next(iter(StorageProvider)),
                storage_key=f"products/{suffix}.jpg",
                storage_url=url,
                is_primary=location_ready,
                status=(
                    StorageLocationStatus.READY
                    if location_ready
                    else StorageLocationStatus.PENDING
                ),
            )
        )
        db_session.add(
            ProductMedia(
                id=uuid.uuid4(),
                product_id=product.id,
                media_asset_id=asset.id,
                media_role=media_role,
                display_order=0,
            )
        )
        await db_session.commit()
        return url

    return factory