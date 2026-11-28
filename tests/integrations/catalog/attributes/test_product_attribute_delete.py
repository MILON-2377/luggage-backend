import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.core.enums.record_status import RecordStatus
from app.modules.catalog.enums import (
    AttributeDataType,
    ProductCategoryStatus,
)
from app.modules.catalog.models.category_attribute import CategoryAttribute
from app.modules.catalog.models.product import Product
from app.modules.catalog.models.product_attribute import ProductAttribute
from app.modules.catalog.models.product_attribute_option import (
    ProductAttributeOption,
)
from app.modules.catalog.models.product_attribute_value import ProductAttributeValue
from app.modules.catalog.models.product_category import ProductCategory


@pytest.mark.asyncio
async def test_delete_product_attribute(
    client: AsyncClient,
    db_session,
) -> None:
    attribute_id = uuid.uuid4()
    option_ids = [uuid.uuid4(), uuid.uuid4()]

    attribute = ProductAttribute(
        id=attribute_id,
        name=f"Material {uuid.uuid4().hex[:8]}",
        slug=f"material-{uuid.uuid4().hex[:8]}",
        data_type=AttributeDataType.SELECT,
        is_custom_allowed=False,
        options=[
            ProductAttributeOption(
                id=option_ids[0],
                label="Nylon",
                value="nylon",
                display_order=0,
            ),
            ProductAttributeOption(
                id=option_ids[1],
                label="Polyester",
                value="polyester",
                display_order=1,
            ),
        ],
    )

    db_session.add(attribute)
    await db_session.commit()

    response = await client.delete(
        f"/api/v1/admin/catalog/attributes/{attribute_id}",
    )

    assert response.status_code == 204
    assert response.content == b""

    statement = (
        select(ProductAttribute)
        .where(ProductAttribute.id == attribute_id)
        .execution_options(populate_existing=True)
    )
    saved_attribute = (
        await db_session.execute(statement)
    ).scalar_one_or_none()

    assert saved_attribute is None

    statement = select(ProductAttributeOption).where(
        ProductAttributeOption.id.in_(option_ids),
    )
    saved_options = (await db_session.execute(statement)).scalars().all()

    assert saved_options == []


@pytest.mark.asyncio
async def test_delete_product_attribute_returns_not_found(
    client: AsyncClient,
) -> None:
    response = await client.delete(
        f"/api/v1/admin/catalog/attributes/{uuid.uuid4()}",
    )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_delete_product_attribute_rejects_invalid_uuid(
    client: AsyncClient,
) -> None:
    response = await client.delete(
        "/api/v1/admin/catalog/attributes/invalid-uuid",
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_delete_product_attribute_returns_conflict_when_assigned_to_category(
    client: AsyncClient,
    db_session,
) -> None:
    attribute_id = uuid.uuid4()
    category_id = uuid.uuid4()
    option_id = uuid.uuid4()

    attribute = ProductAttribute(
        id=attribute_id,
        name=f"Material {uuid.uuid4().hex[:8]}",
        slug=f"material-{uuid.uuid4().hex[:8]}",
        data_type=AttributeDataType.SELECT,
        is_custom_allowed=False,
        options=[
            ProductAttributeOption(
                id=option_id,
                label="Nylon",
                value="nylon",
                display_order=0,
            ),
        ],
    )

    category = ProductCategory(
        id=category_id,
        name=f"Bags {uuid.uuid4().hex[:8]}",
        slug=f"bags-{uuid.uuid4().hex[:8]}",
        status=ProductCategoryStatus.DRAFT,
    )

    db_session.add_all([attribute, category])
    await db_session.flush()

    db_session.add(
        CategoryAttribute(
            id=uuid.uuid4(),
            category_id=category_id,
            attribute_id=attribute_id,
        ),
    )
    await db_session.commit()

    response = await client.delete(
        f"/api/v1/admin/catalog/attributes/{attribute_id}",
    )

    assert response.status_code == 409

    statement = (
        select(ProductAttribute)
        .where(ProductAttribute.id == attribute_id)
        .execution_options(populate_existing=True)
    )
    saved_attribute = (
        await db_session.execute(statement)
    ).scalar_one_or_none()

    assert saved_attribute is not None

    statement = select(ProductAttributeOption).where(
        ProductAttributeOption.id == option_id,
    )
    saved_option = (
        await db_session.execute(statement)
    ).scalar_one_or_none()

    assert saved_option is not None


@pytest.mark.asyncio
async def test_delete_product_attribute_returns_conflict_when_used_by_product(
    client: AsyncClient,
    db_session,
) -> None:
    attribute_id = uuid.uuid4()
    category_id = uuid.uuid4()
    product_id = uuid.uuid4()
    option_id = uuid.uuid4()

    attribute = ProductAttribute(
        id=attribute_id,
        name=f"Material {uuid.uuid4().hex[:8]}",
        slug=f"material-{uuid.uuid4().hex[:8]}",
        data_type=AttributeDataType.SELECT,
        is_custom_allowed=False,
        options=[
            ProductAttributeOption(
                id=option_id,
                label="Nylon",
                value="nylon",
                display_order=0,
            ),
        ],
    )

    category = ProductCategory(
        id=category_id,
        name=f"Bags {uuid.uuid4().hex[:8]}",
        slug=f"bags-{uuid.uuid4().hex[:8]}",
        status=ProductCategoryStatus.DRAFT,
    )

    product = Product(
        id=product_id,
        category_id=category_id,
        product_code=f"BAG-{uuid.uuid4().hex[:8]}",
        name="Travel Bag",
        slug=f"travel-bag-{uuid.uuid4().hex[:8]}",
        status=RecordStatus.DRAFT,
    )

    db_session.add_all([attribute, category, product])
    await db_session.flush()

    db_session.add(
        ProductAttributeValue(
            id=uuid.uuid4(),
            product_id=product_id,
            attribute_id=attribute_id,
            option_id=option_id,
            value="nylon",
            is_custom=False,
            display_order=0,
        ),
    )
    await db_session.commit()

    response = await client.delete(
        f"/api/v1/admin/catalog/attributes/{attribute_id}",
    )

    assert response.status_code == 409

    statement = (
        select(ProductAttribute)
        .where(ProductAttribute.id == attribute_id)
        .execution_options(populate_existing=True)
    )
    saved_attribute = (
        await db_session.execute(statement)
    ).scalar_one_or_none()

    assert saved_attribute is not None

    statement = select(ProductAttributeOption).where(
        ProductAttributeOption.id == option_id,
    )
    saved_option = (
        await db_session.execute(statement)
    ).scalar_one_or_none()

    assert saved_option is not None