import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

import pytest
import pytest_asyncio
from argon2 import PasswordHasher
from asgi_lifespan import LifespanManager
from httpx import ASGITransport, AsyncClient
from sqlalchemy import Boolean, DateTime, Enum, Integer, String
from sqlalchemy import inspect as sa_inspect
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums.record_status import RecordStatus
from app.main import app
from app.modules.authentication.dependencies.current_admin import get_current_admin
from app.modules.authentication.enums import AdminUserStatus
from app.modules.authentication.models import AdminUser
from app.modules.catalog.enums import (
    AttributeDataType,
    ProductCategoryStatus,
    ProductMediaRole,
)
from app.modules.catalog.models.category_attribute import CategoryAttribute
from app.modules.catalog.models.product import Product
from app.modules.catalog.models.product_attribute import ProductAttribute
from app.modules.catalog.models.product_attribute_option import (
    ProductAttributeOption,
)
from app.modules.catalog.models.product_attribute_value import ProductAttributeValue
from app.modules.catalog.models.product_attribute_value_option import (
    ProductAttributeValueOption,
)
from app.modules.catalog.models.product_category import ProductCategory
from app.modules.catalog.models.product_media import ProductMedia
from app.modules.catalog.models.product_variant import ProductVariant
from app.modules.media.enums import (
    MediaFileRole,
    MediaStatus,
    MediaType,
    StorageLocationStatus,
)
from app.modules.media.models import MediaStorageLocation
from app.modules.media.models.media_asset import MediaAsset
from app.modules.media.models.media_file import MediaFile

PRODUCTS_URL = "/api/v1/admin/catalog/products"


@pytest_asyncio.fixture
async def category(db_session: AsyncSession) -> ProductCategory:
    instance = ProductCategory(
        id=uuid.uuid4(),
        name="Travel Bags",
        slug="travel-bags",
        status=ProductCategoryStatus.ACTIVE,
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
    data_type: AttributeDataType = AttributeDataType.SELECT,
    is_required: bool = False,
    display_order: int = 0,
) -> ProductAttribute:
    attribute = ProductAttribute(
        id=uuid.uuid4(),
        name=name,
        slug=slug,
        data_type=data_type,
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
    return await _create_attribute(
        db_session,
        "Material",
        "material",
        category,
        data_type=AttributeDataType.MULTI_SELECT,
    )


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


@pytest_asyncio.fixture
async def product(db_session: AsyncSession, category: ProductCategory) -> Product:
    instance = Product(
        id=uuid.uuid4(),
        category_id=category.id,
        product_code="PC-EDIT-001",
        name="Edit Me",
        slug="edit-me",
        short_description="Short",
        description="Long description",
        starting_price=Decimal("10.00"),
        currency="USD",
        minimum_order_quantity=5,
        is_featured=False,
        display_order=3,
    )
    db_session.add(instance)
    await db_session.commit()
    return instance


@pytest_asyncio.fixture
async def other_product(db_session: AsyncSession, category: ProductCategory) -> Product:
    instance = Product(
        id=uuid.uuid4(),
        category_id=category.id,
        product_code="PC-OTHER-002",
        name="Other Product",
        slug="other-product",
        minimum_order_quantity=1,
    )
    db_session.add(instance)
    await db_session.commit()
    return instance


async def _make_variant(
    db_session: AsyncSession,
    product_id: uuid.UUID,
    sku: str,
    variant_type: str,
    variant_value: str,
    display_order: int = 0,
) -> ProductVariant:
    variant = ProductVariant(
        id=uuid.uuid4(),
        product_id=product_id,
        sku=sku,
        name=f"{variant_type} {variant_value}",
        variant_type=variant_type,
        variant_value=variant_value,
        additional_price=Decimal("0.00"),
        display_order=display_order,
    )
    db_session.add(variant)
    await db_session.commit()
    return variant


@pytest_asyncio.fixture
async def red_variant(db_session: AsyncSession, product: Product) -> ProductVariant:
    return await _make_variant(db_session, product.id, "SKU-RED", "color", "red", 0)


@pytest_asyncio.fixture
async def blue_variant(db_session: AsyncSession, product: Product) -> ProductVariant:
    return await _make_variant(db_session, product.id, "SKU-BLUE", "color", "blue", 1)


@pytest_asyncio.fixture
async def foreign_variant(
    db_session: AsyncSession, other_product: Product
) -> ProductVariant:
    return await _make_variant(
        db_session, other_product.id, "SKU-FOREIGN", "color", "green", 0
    )


@pytest_asyncio.fixture
async def material_value(
    db_session: AsyncSession,
    product: Product,
    material_attribute: ProductAttribute,
    material_options: list[ProductAttributeOption],
) -> ProductAttributeValue:
    value = ProductAttributeValue(
        id=uuid.uuid4(),
        product_id=product.id,
        attribute_id=material_attribute.id,
        value="Nylon",
        is_custom=False,
        display_order=0,
        selected_options=[
            ProductAttributeValueOption(
                id=uuid.uuid4(),
                option_id=material_options[0].id,
            ),
            ProductAttributeValueOption(
                id=uuid.uuid4(),
                option_id=material_options[1].id,
            ),
        ],
    )
    db_session.add(value)
    await db_session.commit()
    return value


@pytest_asyncio.fixture
async def warranty_value(
    db_session: AsyncSession, product: Product
) -> ProductAttributeValue:
    value = ProductAttributeValue(
        id=uuid.uuid4(),
        product_id=product.id,
        value="2 years",
        is_custom=True,
        custom_attribute_name="Warranty",
        display_order=1,
    )
    db_session.add(value)
    await db_session.commit()
    return value


@pytest_asyncio.fixture
async def origin_value(
    db_session: AsyncSession, product: Product
) -> ProductAttributeValue:
    value = ProductAttributeValue(
        id=uuid.uuid4(),
        product_id=product.id,
        value="Italy",
        is_custom=True,
        custom_attribute_name="Origin",
        display_order=2,
    )
    db_session.add(value)
    await db_session.commit()
    return value


async def _make_asset(
    db_session: AsyncSession, status: MediaStatus = MediaStatus.READY
):
    return await _create_media_asset(db_session, status)


async def _make_media(
    db_session: AsyncSession,
    product_id: uuid.UUID,
    asset_id: uuid.UUID,
    role: str,
    display_order: int = 0,
) -> ProductMedia:
    media = ProductMedia(
        id=uuid.uuid4(),
        product_id=product_id,
        media_asset_id=asset_id,
        media_role=ProductMediaRole(role),
        display_order=display_order,
    )
    db_session.add(media)
    await db_session.commit()
    return media


@pytest_asyncio.fixture
async def second_media_asset(db_session: AsyncSession) -> MediaAsset:
    return await _make_asset(db_session)


@pytest_asyncio.fixture
async def primary_media(
    db_session: AsyncSession, product: Product, ready_media_asset: MediaAsset
) -> ProductMedia:
    return await _make_media(db_session, product.id, ready_media_asset.id, "primary", 0)


@pytest_asyncio.fixture
async def gallery_media(
    db_session: AsyncSession, product: Product, second_media_asset: MediaAsset
) -> ProductMedia:
    return await _make_media(
        db_session, product.id, second_media_asset.id, "gallery", 1
    )


def _fill_required(model: type, **values):
    for column in sa_inspect(model).columns:
        if column.key in values or column.nullable:
            continue
        if column.default is not None or column.server_default is not None:
            continue
        if column.foreign_keys:
            raise ValueError(f"{model.__name__}.{column.key} must be passed explicitly")
        column_type = column.type
        if isinstance(column_type, Enum):
            values[column.key] = (
                next(iter(column_type.enum_class))
                if column_type.enum_class
                else column_type.enums[0]
            )
        elif isinstance(column_type, String):
            values[column.key] = f"https://test/{uuid.uuid4().hex}"[
                : column_type.length or 255
            ]
        elif isinstance(column_type, Boolean):
            values[column.key] = False
        elif isinstance(column_type, Integer):
            values[column.key] = 1
        elif isinstance(column_type, DateTime):
            values[column.key] = datetime.now(UTC)
        else:
            raise TypeError(f"Cannot fill {model.__name__}.{column.key}")
    return model(**values)


async def attach_original_file(
    db_session: AsyncSession,
    asset_id: uuid.UUID,
    url: str,
) -> None:
    media_file = MediaFile(
        id=uuid.uuid4(),
        media_asset_id=asset_id,
        file_role=MediaFileRole.ORIGINAL,
        file_format="jpg",
        mime_type="image/jpeg",
        file_size=1024,
    )
    db_session.add(media_file)
    await db_session.flush()

    db_session.add(
        _fill_required(
            MediaStorageLocation,
            id=uuid.uuid4(),
            media_file_id=media_file.id,
            is_primary=True,
            status=StorageLocationStatus.READY,
            storage_url=url,
        )
    )
    await db_session.commit()


@pytest_asyncio.fixture
async def admin(db_session: AsyncSession) -> AdminUser:
    now = datetime.now(UTC)

    instance = AdminUser(
        id=uuid.uuid4(),
        email=f"product-admin-{uuid.uuid4().hex[:12]}@example.com",
        password_hash=PasswordHasher().hash("CorrectPassword123!"),
        status=AdminUserStatus.ACTIVE,
        email_verified_at=now,
        password_changed_at=now,
        failed_login_attempts=0,
        locked_until=None,
    )

    db_session.add(instance)
    await db_session.commit()

    yield instance

    await db_session.delete(instance)
    await db_session.commit()



@pytest_asyncio.fixture
async def client(admin: AdminUser):
    app.dependency_overrides[get_current_admin] = lambda: admin

    try:
        async with LifespanManager(
            app,
            startup_timeout=30,
            shutdown_timeout=30,
        ):
            async with AsyncClient(
                transport=ASGITransport(app=app),
                base_url="http://test",
            ) as test_client:
                yield test_client
    finally:
        app.dependency_overrides.clear()