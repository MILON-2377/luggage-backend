import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.modules.catalog.enums import AttributeDataType
from app.modules.catalog.models.product_attribute import ProductAttribute
from app.modules.catalog.models.product_attribute_option import (
    ProductAttributeOption,
)


@pytest.mark.asyncio
async def test_get_product_attribute(
    client: AsyncClient,
    db_session,
) -> None:
    attribute_id = uuid.uuid4()

    attribute = ProductAttribute(
        id=attribute_id,
        name=f"Material {uuid.uuid4().hex[:8]}",
        slug=f"material-{uuid.uuid4().hex[:8]}",
        description="Bag material",
        data_type=AttributeDataType.SELECT,
        is_custom_allowed=False,
        options=[
            ProductAttributeOption(
                id=uuid.uuid4(),
                label="Nylon",
                value="nylon",
                display_order=0,
            ),
            ProductAttributeOption(
                id=uuid.uuid4(),
                label="Polyester",
                value="polyester",
                display_order=1,
            ),
        ],
    )

    db_session.add(attribute)
    await db_session.commit()

    response = await client.get(
        f"/api/v1/admin/catalog/attributes/{attribute_id}",
    )

    assert response.status_code == 200, response.json()

    result = response.json()

    assert result["attribute_id"] == str(attribute_id)
    assert result["name"] == attribute.name
    assert result["slug"] == attribute.slug
    assert result["description"] == "Bag material"
    assert result["data_type"] == AttributeDataType.SELECT.value
    assert result["unit"] is None
    assert result["is_custom_allowed"] is False

    assert len(result["options"]) == 2
    assert result["options"][0]["label"] == "Nylon"
    assert result["options"][0]["value"] == "nylon"
    assert result["options"][0]["display_order"] == 0
    assert result["options"][1]["label"] == "Polyester"
    assert result["options"][1]["value"] == "polyester"
    assert result["options"][1]["display_order"] == 1

    statement = select(ProductAttribute).where(
        ProductAttribute.id == attribute_id,
    )
    saved_attribute = await db_session.scalar(statement)

    assert saved_attribute is not None


@pytest.mark.asyncio
async def test_get_product_attribute_without_options(
    client: AsyncClient,
    db_session,
) -> None:
    attribute_id = uuid.uuid4()

    attribute = ProductAttribute(
        id=attribute_id,
        name=f"Weight {uuid.uuid4().hex[:8]}",
        slug=f"weight-{uuid.uuid4().hex[:8]}",
        description="Product weight",
        data_type=AttributeDataType.NUMBER,
        unit="kg",
        is_custom_allowed=False,
    )

    db_session.add(attribute)
    await db_session.commit()

    response = await client.get(
        f"/api/v1/admin/catalog/attributes/{attribute_id}",
    )

    assert response.status_code == 200, response.json()

    result = response.json()

    assert result["attribute_id"] == str(attribute_id)
    assert result["data_type"] == AttributeDataType.NUMBER.value
    assert result["unit"] == "kg"
    assert result["options"] == []


@pytest.mark.asyncio
async def test_get_product_attribute_returns_not_found(
    client: AsyncClient,
) -> None:
    response = await client.get(
        f"/api/v1/admin/catalog/attributes/{uuid.uuid4()}",
    )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_get_product_attribute_rejects_invalid_uuid(
    client: AsyncClient,
) -> None:
    response = await client.get(
        "/api/v1/admin/catalog/attributes/invalid-uuid",
    )

    assert response.status_code == 422
