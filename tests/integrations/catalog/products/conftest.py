import uuid
from collections.abc import Callable
from typing import Any

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.catalog.enums import AttributeDataType
from app.modules.catalog.models.category_attribute import CategoryAttribute
from app.modules.catalog.models.product_attribute import ProductAttribute
from app.modules.catalog.models.product_attribute_option import (
    ProductAttributeOption,
)
from app.modules.catalog.models.product_category import ProductCategory
from app.modules.media.enums import MediaStatus, MediaType
from app.modules.media.models.media_asset import MediaAsset

PRODUCTS_URL = "/api/v1/admin/catalog/products"


@pytest_asyncio.fixture
async def category(db_session: AsyncSession) -> ProductCategory:
    instance = ProductCategory(
        id=uuid.uuid4(),
        name="Travel Bags",
        slug="travel-bags",
    )
    db_session.add(instance)
    await db_session.commit()
    return instance


async def _create_attribute(
    db_session: AsyncSession,
    name: str,
    slug: str,
    category: ProductCategory | None = None,
    *,
    is_required: bool = False,
    display_order: int = 0,
) -> ProductAttribute:
    attribute = ProductAttribute(
        id=uuid.uuid4(),
        name=name,
        slug=slug,
        data_type=AttributeDataType("select"),
    )
    db_session.add(attribute)
    await db_session.flush()

    if category is not None:
        db_session.add(
            CategoryAttribute(
                id=uuid.uuid4(),
                category_id=category.id,
                attribute_id=attribute.id,
                is_required=is_required,
                display_order=display_order,
            )
        )

    await db_session.commit()
    return attribute


@pytest_asyncio.fixture
async def material_attribute(
    db_session: AsyncSession,
    category: ProductCategory,
) -> ProductAttribute:
    return await _create_attribute(db_session, "Material", "material", category)


@pytest_asyncio.fixture
async def required_attribute(
    db_session: AsyncSession,
    category: ProductCategory,
) -> ProductAttribute:
    return await _create_attribute(
        db_session,
        "Capacity",
        "capacity",
        category,
        is_required=True,
        display_order=1,
    )


@pytest_asyncio.fixture
async def stray_attribute(db_session: AsyncSession) -> ProductAttribute:
    return await _create_attribute(db_session, "Stray", "stray")


@pytest_asyncio.fixture
async def material_options(
    db_session: AsyncSession,
    material_attribute: ProductAttribute,
) -> list[ProductAttributeOption]:
    options = [
        ProductAttributeOption(
            id=uuid.uuid4(),
            attribute_id=material_attribute.id,
            label=label,
            value=label.lower(),
            display_order=index,
        )
        for index, label in enumerate(["Nylon", "Leather", "Polyester"])
    ]
    db_session.add_all(options)
    await db_session.commit()
    return options


@pytest_asyncio.fixture
async def foreign_option(db_session: AsyncSession) -> ProductAttributeOption:
    attribute = await _create_attribute(db_session, "Color", "color")

    option = ProductAttributeOption(
        id=uuid.uuid4(),
        attribute_id=attribute.id,
        label="Black",
        value="black",
        display_order=0,
    )
    db_session.add(option)
    await db_session.commit()
    return option


async def _create_media_asset(
    db_session: AsyncSession,
    status: MediaStatus,
) -> MediaAsset:
    asset = MediaAsset(
        id=uuid.uuid4(),
        original_filename="bag.jpg",
        media_type=next(iter(MediaType)),
        status=status,
    )
    db_session.add(asset)
    await db_session.commit()
    return asset


@pytest_asyncio.fixture
async def ready_media_asset(db_session: AsyncSession) -> MediaAsset:
    return await _create_media_asset(db_session, MediaStatus.READY)


@pytest_asyncio.fixture
async def pending_media_asset(db_session: AsyncSession) -> MediaAsset:
    return await _create_media_asset(db_session, MediaStatus.PENDING)


@pytest.fixture
def product_payload(category: ProductCategory) -> Callable[..., dict[str, Any]]:
    def factory(**overrides: Any) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "category_id": str(category.id),
            "product_code": f"PC-{uuid.uuid4().hex[:8].upper()}",
            "name": f"Product {uuid.uuid4().hex[:8]}",
            "minimum_order_quantity": 10,
        }
        payload.update(overrides)
        return payload

    return factory