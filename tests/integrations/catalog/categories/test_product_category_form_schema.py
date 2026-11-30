
import uuid

import pytest
from httpx import AsyncClient

from app.modules.catalog.enums import (
    AttributeDataType,
    ProductCategoryStatus,
)
from app.modules.catalog.models.category_attribute import CategoryAttribute
from app.modules.catalog.models.product_attribute import ProductAttribute
from app.modules.catalog.models.product_attribute_option import (
    ProductAttributeOption,
)
from app.modules.catalog.models.product_category import ProductCategory


def create_category(
    status: ProductCategoryStatus = ProductCategoryStatus.ACTIVE,
) -> ProductCategory:
    unique = uuid.uuid4().hex[:8]

    return ProductCategory(
        id=uuid.uuid4(),
        name=f"Travel Bags {unique}",
        slug=f"travel-bags-{unique}",
        display_order=0,
        status=status,
    )


@pytest.mark.asyncio
async def test_get_product_category_form_schema_without_attributes(
    client: AsyncClient,
    db_session,
) -> None:
    category = create_category()

    db_session.add(category)
    await db_session.commit()

    response = await client.get(
        f"/api/v1/admin/catalog/categories/{category.id}/product-form-schema",
    )

    assert response.status_code == 200, response.json()

    result = response.json()

    assert result["category_id"] == str(category.id)
    assert result["name"] == category.name
    assert result["slug"] == category.slug
    assert result["attributes"] == []


@pytest.mark.asyncio
async def test_get_product_category_form_schema_returns_attributes(
    client: AsyncClient,
    db_session,
) -> None:
    category = create_category()

    material = ProductAttribute(
        id=uuid.uuid4(),
        name=f"Material {uuid.uuid4().hex[:8]}",
        slug=f"material-{uuid.uuid4().hex[:8]}",
        description="Bag material",
        data_type=AttributeDataType.SELECT,
        is_custom_allowed=True,
    )

    capacity = ProductAttribute(
        id=uuid.uuid4(),
        name=f"Capacity {uuid.uuid4().hex[:8]}",
        slug=f"capacity-{uuid.uuid4().hex[:8]}",
        description="Bag capacity",
        data_type=AttributeDataType.NUMBER,
        unit="L",
        is_custom_allowed=False,
    )

    db_session.add_all([category, material, capacity])
    await db_session.flush()

    db_session.add_all(
        [
            CategoryAttribute(
                id=uuid.uuid4(),
                category_id=category.id,
                attribute_id=capacity.id,
                is_required=False,
                display_order=2,
            ),
            CategoryAttribute(
                id=uuid.uuid4(),
                category_id=category.id,
                attribute_id=material.id,
                is_required=True,
                display_order=1,
            ),
        ]
    )

    await db_session.commit()

    response = await client.get(
        f"/api/v1/admin/catalog/categories/{category.id}/product-form-schema",
    )

    assert response.status_code == 200, response.json()

    result = response.json()
    attributes = result["attributes"]

    assert len(attributes) == 2

    # Attributes should follow category display order.
    assert attributes[0]["attribute_id"] == str(material.id)
    assert attributes[1]["attribute_id"] == str(capacity.id)

    material_result = attributes[0]
    assert material_result["name"] == material.name
    assert material_result["slug"] == material.slug
    assert material_result["description"] == material.description
    assert material_result["data_type"] == AttributeDataType.SELECT.value
    assert material_result["unit"] is None
    assert material_result["is_custom_allowed"] is True
    assert material_result["is_required"] is True
    assert material_result["display_order"] == 1

    capacity_result = attributes[1]
    assert capacity_result["name"] == capacity.name
    assert capacity_result["data_type"] == AttributeDataType.NUMBER.value
    assert capacity_result["unit"] == "L"
    assert capacity_result["is_custom_allowed"] is False
    assert capacity_result["is_required"] is False
    assert capacity_result["display_order"] == 2


@pytest.mark.asyncio
async def test_get_product_category_form_schema_returns_options_in_display_order(
    client: AsyncClient,
    db_session,
) -> None:
    category = create_category()

    material = ProductAttribute(
        id=uuid.uuid4(),
        name=f"Material {uuid.uuid4().hex[:8]}",
        slug=f"material-{uuid.uuid4().hex[:8]}",
        data_type=AttributeDataType.SELECT,
        is_custom_allowed=False,
    )

    db_session.add_all([category, material])
    await db_session.flush()

    db_session.add(
        CategoryAttribute(
            id=uuid.uuid4(),
            category_id=category.id,
            attribute_id=material.id,
            is_required=True,
            display_order=0,
        )
    )

    nylon = ProductAttributeOption(
        id=uuid.uuid4(),
        attribute_id=material.id,
        label="Nylon",
        value="nylon",
        display_order=2,
    )

    polyester = ProductAttributeOption(
        id=uuid.uuid4(),
        attribute_id=material.id,
        label="Polyester",
        value="polyester",
        display_order=1,
    )

    leather = ProductAttributeOption(
        id=uuid.uuid4(),
        attribute_id=material.id,
        label="Leather",
        value="leather",
        display_order=0,
    )

    db_session.add_all([nylon, polyester, leather])
    await db_session.commit()

    response = await client.get(
        f"/api/v1/admin/catalog/categories/{category.id}/product-form-schema",
    )

    assert response.status_code == 200, response.json()

    result = response.json()
    attributes = result["attributes"]

    assert len(attributes) == 1

    options = attributes[0]["options"]

    assert len(options) == 3

    assert [option["label"] for option in options] == [
        "Leather",
        "Polyester",
        "Nylon",
    ]

    assert [option["value"] for option in options] == [
        "leather",
        "polyester",
        "nylon",
    ]

    assert [option["display_order"] for option in options] == [0, 1, 2]


@pytest.mark.asyncio
async def test_get_product_category_form_schema_rejects_inactive_category(
    client: AsyncClient,
    db_session,
) -> None:
    category = create_category(ProductCategoryStatus.DRAFT)

    db_session.add(category)
    await db_session.commit()

    response = await client.get(
        f"/api/v1/admin/catalog/categories/{category.id}/product-form-schema",
    )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_get_product_category_form_schema_rejects_missing_category(
    client: AsyncClient,
) -> None:
    response = await client.get(
        f"/api/v1/admin/catalog/categories/{uuid.uuid4()}/product-form-schema",
    )

    assert response.status_code == 404




@pytest.mark.asyncio
async def test_get_product_category_form_schema_rejects_archived_category(
    client: AsyncClient,
    db_session,
) -> None:
    category = create_category(ProductCategoryStatus.ARCHIVED)

    db_session.add(category)
    await db_session.commit()

    response = await client.get(
        f"/api/v1/admin/catalog/categories/{category.id}/product-form-schema",
    )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_get_product_category_form_schema_returns_empty_options(
    client: AsyncClient,
    db_session,
) -> None:
    category = create_category()

    attribute = ProductAttribute(
        id=uuid.uuid4(),
        name=f"Material {uuid.uuid4().hex[:8]}",
        slug=f"material-{uuid.uuid4().hex[:8]}",
        data_type=AttributeDataType.SELECT,
        is_custom_allowed=False,
    )

    db_session.add_all([category, attribute])
    await db_session.flush()

    db_session.add(
        CategoryAttribute(
            id=uuid.uuid4(),
            category_id=category.id,
            attribute_id=attribute.id,
            is_required=True,
            display_order=0,
        )
    )

    await db_session.commit()

    response = await client.get(
        f"/api/v1/admin/catalog/categories/{category.id}/product-form-schema",
    )

    assert response.status_code == 200, response.json()

    result = response.json()

    assert len(result["attributes"]) == 1
    assert result["attributes"][0]["attribute_id"] == str(attribute.id)
    assert result["attributes"][0]["options"] == []



@pytest.mark.asyncio
async def test_get_product_category_form_schema_returns_multi_select_options(
    client: AsyncClient,
    db_session,
) -> None:
    category = create_category()

    attribute = ProductAttribute(
        id=uuid.uuid4(),
        name=f"Features {uuid.uuid4().hex[:8]}",
        slug=f"features-{uuid.uuid4().hex[:8]}",
        data_type=AttributeDataType.MULTI_SELECT,
        is_custom_allowed=True,
    )

    db_session.add_all([category, attribute])
    await db_session.flush()

    db_session.add(
        CategoryAttribute(
            id=uuid.uuid4(),
            category_id=category.id,
            attribute_id=attribute.id,
            is_required=False,
            display_order=0,
        )
    )

    options = [
        ProductAttributeOption(
            id=uuid.uuid4(),
            attribute_id=attribute.id,
            label="Water Resistant",
            value="water-resistant",
            display_order=0,
        ),
        ProductAttributeOption(
            id=uuid.uuid4(),
            attribute_id=attribute.id,
            label="Expandable",
            value="expandable",
            display_order=1,
        ),
        ProductAttributeOption(
            id=uuid.uuid4(),
            attribute_id=attribute.id,
            label="Anti Theft",
            value="anti-theft",
            display_order=2,
        ),
    ]

    db_session.add_all(options)
    await db_session.commit()

    response = await client.get(
        f"/api/v1/admin/catalog/categories/{category.id}/product-form-schema",
    )

    assert response.status_code == 200, response.json()

    result = response.json()

    assert len(result["attributes"]) == 1

    attribute_result = result["attributes"][0]

    assert attribute_result["attribute_id"] == str(attribute.id)
    assert attribute_result["data_type"] == AttributeDataType.MULTI_SELECT.value
    assert attribute_result["is_custom_allowed"] is True
    assert attribute_result["is_required"] is False

    assert [option["value"] for option in attribute_result["options"]] == [
        "water-resistant",
        "expandable",
        "anti-theft",
    ]