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
async def test_update_product_attribute(
    client: AsyncClient,
    db_session,
) -> None:
    attribute_id = uuid.uuid4()

    attribute = ProductAttribute(
        id=attribute_id,
        name=f"Material {uuid.uuid4().hex[:8]}",
        slug=f"material-{uuid.uuid4().hex[:8]}",
        description="Original description",
        data_type=AttributeDataType.NUMBER,
        unit="kg",
        is_custom_allowed=False,
    )

    db_session.add(attribute)
    await db_session.commit()

    new_name = f"Weight {uuid.uuid4().hex[:8]}"

    response = await client.patch(
        f"/api/v1/admin/catalog/attributes/{attribute_id}",
        json={
            "name": new_name,
            "description": "Updated description",
            "unit": "g",
        },
    )

    assert response.status_code == 200, response.json()

    result = response.json()

    assert result["attribute_id"] == str(attribute_id)
    assert result["name"] == new_name
    assert result["slug"] == new_name.lower().replace(" ", "-")
    assert result["description"] == "Updated description"
    assert result["data_type"] == AttributeDataType.NUMBER.value
    assert result["unit"] == "g"
    assert result["is_custom_allowed"] is False
    assert result["options"] == []

    await db_session.refresh(attribute)

    assert attribute.name == new_name
    assert attribute.description == "Updated description"
    assert attribute.unit == "g"


@pytest.mark.asyncio
async def test_update_product_attribute_preserves_omitted_fields_and_options(
    client: AsyncClient,
    db_session,
) -> None:
    attribute_id = uuid.uuid4()

    attribute = ProductAttribute(
        id=attribute_id,
        name=f"Material {uuid.uuid4().hex[:8]}",
        slug=f"material-{uuid.uuid4().hex[:8]}",
        description="Original description",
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

    original_name = attribute.name
    original_slug = attribute.slug

    response = await client.patch(
        f"/api/v1/admin/catalog/attributes/{attribute_id}",
        json={"description": "Updated description"},
    )

    assert response.status_code == 200, response.json()

    result = response.json()

    assert result["name"] == original_name
    assert result["slug"] == original_slug
    assert result["description"] == "Updated description"
    assert len(result["options"]) == 2
    assert {item["value"] for item in result["options"]} == {
        "nylon",
        "polyester",
    }

    await db_session.refresh(attribute)

    assert attribute.name == original_name
    assert attribute.slug == original_slug
    assert attribute.description == "Updated description"


@pytest.mark.asyncio
async def test_update_product_attribute_replaces_options(
    client: AsyncClient,
    db_session,
) -> None:
    attribute_id = uuid.uuid4()
    nylon_id = uuid.uuid4()
    polyester_id = uuid.uuid4()

    attribute = ProductAttribute(
        id=attribute_id,
        name=f"Material {uuid.uuid4().hex[:8]}",
        slug=f"material-{uuid.uuid4().hex[:8]}",
        data_type=AttributeDataType.SELECT,
        is_custom_allowed=False,
        options=[
            ProductAttributeOption(
                id=nylon_id,
                label="Nylon",
                value="nylon",
                display_order=0,
            ),
            ProductAttributeOption(
                id=polyester_id,
                label="Polyester",
                value="polyester",
                display_order=1,
            ),
        ],
    )

    db_session.add(attribute)
    await db_session.commit()

    new_option_id = uuid.uuid4()

    response = await client.patch(
        f"/api/v1/admin/catalog/attributes/{attribute_id}",
        json={
            "options": [
                {
                    "option_id": str(nylon_id),
                    "label": "Recycled Nylon",
                    "value": "recycled-nylon",
                    "display_order": 0,
                },
                {
                    "label": "Leather",
                    "value": "leather",
                    "display_order": 1,
                },
            ],
        },
    )

    assert response.status_code == 200, response.json()

    result = response.json()
    options = result["options"]

    assert len(options) == 2
    assert {option["value"] for option in options} == {"recycled-nylon", "leather"}

    updated_nylon = next(
        option for option in options if option["option_id"] == str(nylon_id)
    )
    assert updated_nylon["label"] == "Recycled Nylon"

    statement = select(ProductAttributeOption).where(
        ProductAttributeOption.attribute_id == attribute_id,
    )
    saved_options = (await db_session.execute(statement)).scalars().all()

    assert len(saved_options) == 2
    assert polyester_id not in {option.id for option in saved_options}


@pytest.mark.asyncio
async def test_update_product_attribute_returns_not_found(
    client: AsyncClient,
) -> None:
    response = await client.patch(
        f"/api/v1/admin/catalog/attributes/{uuid.uuid4()}",
        json={"description": "Updated description"},
    )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_update_product_attribute_rejects_invalid_uuid(
    client: AsyncClient,
) -> None:
    response = await client.patch(
        "/api/v1/admin/catalog/attributes/invalid-uuid",
        json={"description": "Updated description"},
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_update_product_attribute_rejects_empty_name(
    client: AsyncClient,
    db_session,
) -> None:
    attribute_id = uuid.uuid4()

    attribute = ProductAttribute(
        id=attribute_id,
        name=f"Material {uuid.uuid4().hex[:8]}",
        slug=f"material-{uuid.uuid4().hex[:8]}",
        data_type=AttributeDataType.TEXT,
        is_custom_allowed=False,
    )

    db_session.add(attribute)
    await db_session.commit()

    response = await client.patch(
        f"/api/v1/admin/catalog/attributes/{attribute_id}",
        json={"name": ""},
    )

    assert response.status_code == 422
