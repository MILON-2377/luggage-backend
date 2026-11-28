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
async def test_create_product_attribute(
    client: AsyncClient,
    db_session,
) -> None:
    name = f"Material {uuid.uuid4().hex[:8]}"
    expected_slug = name.lower().replace(" ", "-")

    payload = {
        "name": name,
        "description": "Bag material",
        "data_type": AttributeDataType.SELECT.value,
        "unit": None,
        "is_custom_allowed": False,
        "options": [
            {
                "label": "Nylon",
                "value": "nylon",
                "display_order": 0,
            },
            {
                "label": "Polyester",
                "value": "polyester",
                "display_order": 1,
            },
        ],
    }

    response = await client.post(
        "/api/v1/admin/catalog/attributes",
        json=payload,
    )

    assert response.status_code == 201, response.json()

    result = response.json()

    attribute_id = uuid.UUID(result["attribute_id"])

    assert result["name"] == name
    assert result["slug"] == expected_slug
    assert result["data_type"] == AttributeDataType.SELECT.value
    assert result["unit"] is None
    assert result["is_custom_allowed"] is False
    assert len(result["options"]) == 2

    statement = select(ProductAttribute).where(
        ProductAttribute.id == attribute_id,
    )
    attribute = await db_session.scalar(statement)

    assert attribute is not None
    assert attribute.name == name
    assert attribute.slug == expected_slug
    assert attribute.description == payload["description"]
    assert attribute.data_type == AttributeDataType.SELECT

    options_statement = (
        select(ProductAttributeOption)
        .where(ProductAttributeOption.attribute_id == attribute_id)
        .order_by(ProductAttributeOption.display_order)
    )
    options = list((await db_session.scalars(options_statement)).all())

    assert len(options) == 2
    assert options[0].label == "Nylon"
    assert options[0].value == "nylon"
    assert options[1].label == "Polyester"
    assert options[1].value == "polyester"


@pytest.mark.asyncio
async def test_create_product_attribute_rejects_duplicate_name(
    client: AsyncClient,
    db_session,
) -> None:
    name = f"Material {uuid.uuid4().hex[:8]}"

    db_session.add(
        ProductAttribute(
            id=uuid.uuid4(),
            name=name,
            slug=name.lower().replace(" ", "-"),
            data_type=AttributeDataType.TEXT,
        )
    )
    await db_session.commit()

    response = await client.post(
        "/api/v1/admin/catalog/attributes",
        json={
            "name": name,
            "data_type": AttributeDataType.TEXT.value,
            "options": [],
        },
    )

    assert response.status_code == 409


@pytest.mark.asyncio
async def test_create_product_attribute_rejects_duplicate_slug(
    client: AsyncClient,
    db_session,
) -> None:
    suffix = uuid.uuid4().hex[:8]

    db_session.add(
        ProductAttribute(
            id=uuid.uuid4(),
            name=f"Travel Material {suffix}",
            slug=f"travel-material-{suffix}",
            data_type=AttributeDataType.TEXT,
        )
    )
    await db_session.commit()

    response = await client.post(
        "/api/v1/admin/catalog/attributes",
        json={
            "name": f"Travel-Material {suffix}",
            "data_type": AttributeDataType.TEXT.value,
            "options": [],
        },
    )

    assert response.status_code == 409


@pytest.mark.asyncio
async def test_create_product_attribute_rejects_options_for_text_type(
    client: AsyncClient,
) -> None:
    response = await client.post(
        "/api/v1/admin/catalog/attributes",
        json={
            "name": f"Material {uuid.uuid4().hex[:8]}",
            "data_type": AttributeDataType.TEXT.value,
            "options": [
                {
                    "label": "Nylon",
                    "value": "nylon",
                    "display_order": 0,
                },
            ],
        },
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_create_product_attribute_rejects_duplicate_option_values(
    client: AsyncClient,
) -> None:
    response = await client.post(
        "/api/v1/admin/catalog/attributes",
        json={
            "name": f"Material {uuid.uuid4().hex[:8]}",
            "data_type": AttributeDataType.SELECT.value,
            "options": [
                {
                    "label": "Nylon",
                    "value": "nylon",
                    "display_order": 0,
                },
                {
                    "label": "NYLON",
                    "value": "NYLON",
                    "display_order": 1,
                },
            ],
        },
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_create_product_attribute_rejects_custom_allowed_for_text_type(
    client: AsyncClient,
) -> None:
    response = await client.post(
        "/api/v1/admin/catalog/attributes",
        json={
            "name": f"Material {uuid.uuid4().hex[:8]}",
            "data_type": AttributeDataType.TEXT.value,
            "is_custom_allowed": True,
            "options": [],
        },
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_create_product_attribute_rejects_unit_for_text_type(
    client: AsyncClient,
) -> None:
    response = await client.post(
        "/api/v1/admin/catalog/attributes",
        json={
            "name": f"Material {uuid.uuid4().hex[:8]}",
            "data_type": AttributeDataType.TEXT.value,
            "unit": "cm",
            "options": [],
        },
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_create_product_attribute_rejects_empty_name(
    client: AsyncClient,
) -> None:
    response = await client.post(
        "/api/v1/admin/catalog/attributes",
        json={
            "name": "   ",
            "data_type": AttributeDataType.TEXT.value,
            "options": [],
        },
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_create_product_attribute_rejects_negative_option_display_order(
    client: AsyncClient,
) -> None:
    response = await client.post(
        "/api/v1/admin/catalog/attributes",
        json={
            "name": f"Material {uuid.uuid4().hex[:8]}",
            "data_type": AttributeDataType.SELECT.value,
            "options": [
                {
                    "label": "Nylon",
                    "value": "nylon",
                    "display_order": -1,
                },
            ],
        },
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_list_product_attributes(
    client: AsyncClient,
    db_session,
) -> None:
    suffix = uuid.uuid4().hex[:8]

    attributes = [
        ProductAttribute(
            id=uuid.uuid4(),
            name=f"Material A {suffix}",
            slug=f"material-a-{suffix}",
            data_type=AttributeDataType.TEXT,
        ),
        ProductAttribute(
            id=uuid.uuid4(),
            name=f"Material B {suffix}",
            slug=f"material-b-{suffix}",
            data_type=AttributeDataType.NUMBER,
        ),
        ProductAttribute(
            id=uuid.uuid4(),
            name=f"Material C {suffix}",
            slug=f"material-c-{suffix}",
            data_type=AttributeDataType.SELECT,
        ),
    ]
    db_session.add_all(attributes)
    await db_session.commit()

    response = await client.get(
        "/api/v1/admin/catalog/attributes",
        params={"page": 1, "page_size": 2},
    )

    assert response.status_code == 200, response.json()

    result = response.json()

    assert len(result["items"]) == 2
    assert result["pagination"]["page"] == 1
    assert result["pagination"]["page_size"] == 2
    assert result["pagination"]["total_items"] >= 3
    assert result["pagination"]["total_pages"] >= 2
    assert result["pagination"]["has_previous"] is False
    assert result["pagination"]["has_next"] is True


@pytest.mark.asyncio
async def test_list_product_attributes_searches_by_name(
    client: AsyncClient,
    db_session,
) -> None:
    suffix = uuid.uuid4().hex[:8]
    name = f"Waterproof Fabric {suffix}"

    db_session.add(
        ProductAttribute(
            id=uuid.uuid4(),
            name=name,
            slug=f"waterproof-fabric-{suffix}",
            data_type=AttributeDataType.TEXT,
        )
    )
    await db_session.commit()

    response = await client.get(
        "/api/v1/admin/catalog/attributes",
        params={"search": name},
    )

    assert response.status_code == 200, response.json()

    result = response.json()

    assert any(item["name"] == name for item in result["items"])


@pytest.mark.asyncio
async def test_list_product_attributes_searches_by_slug(
    client: AsyncClient,
    db_session,
) -> None:
    suffix = uuid.uuid4().hex[:8]
    slug = f"waterproof-fabric-{suffix}"

    db_session.add(
        ProductAttribute(
            id=uuid.uuid4(),
            name=f"Fabric {suffix}",
            slug=slug,
            data_type=AttributeDataType.TEXT,
        )
    )
    await db_session.commit()

    response = await client.get(
        "/api/v1/admin/catalog/attributes",
        params={"search": slug},
    )

    assert response.status_code == 200, response.json()

    result = response.json()

    assert any(item["slug"] == slug for item in result["items"])


@pytest.mark.asyncio
async def test_list_product_attributes_filters_by_data_type(
    client: AsyncClient,
    db_session,
) -> None:
    suffix = uuid.uuid4().hex[:8]

    db_session.add_all(
        [
            ProductAttribute(
                id=uuid.uuid4(),
                name=f"Weight {suffix}",
                slug=f"weight-{suffix}",
                data_type=AttributeDataType.NUMBER,
            ),
            ProductAttribute(
                id=uuid.uuid4(),
                name=f"Color {suffix}",
                slug=f"color-{suffix}",
                data_type=AttributeDataType.SELECT,
            ),
        ]
    )
    await db_session.commit()

    response = await client.get(
        "/api/v1/admin/catalog/attributes",
        params={"data_type": AttributeDataType.NUMBER.value},
    )

    assert response.status_code == 200, response.json()

    result = response.json()

    assert result["items"]
    assert all(
        item["data_type"] == AttributeDataType.NUMBER.value for item in result["items"]
    )


@pytest.mark.asyncio
async def test_list_product_attributes_combines_search_and_data_type(
    client: AsyncClient,
    db_session,
) -> None:
    suffix = uuid.uuid4().hex[:8]
    name = f"Bag Weight {suffix}"

    db_session.add_all(
        [
            ProductAttribute(
                id=uuid.uuid4(),
                name=name,
                slug=f"bag-weight-{suffix}",
                data_type=AttributeDataType.NUMBER,
            ),
            ProductAttribute(
                id=uuid.uuid4(),
                name=f"Bag Color {suffix}",
                slug=f"bag-color-{suffix}",
                data_type=AttributeDataType.SELECT,
            ),
        ]
    )
    await db_session.commit()

    response = await client.get(
        "/api/v1/admin/catalog/attributes",
        params={
            "search": suffix,
            "data_type": AttributeDataType.NUMBER.value,
        },
    )

    assert response.status_code == 200, response.json()

    result = response.json()

    assert any(item["name"] == name for item in result["items"])
    assert all(
        item["data_type"] == AttributeDataType.NUMBER.value for item in result["items"]
    )


@pytest.mark.asyncio
async def test_list_product_attributes_returns_empty_results(
    client: AsyncClient,
) -> None:
    response = await client.get(
        "/api/v1/admin/catalog/attributes",
        params={"search": f"nonexistent-{uuid.uuid4().hex}"},
    )

    assert response.status_code == 200, response.json()

    result = response.json()

    assert result["items"] == []
    assert result["pagination"]["total_items"] == 0
    assert result["pagination"]["total_pages"] == 0
    assert result["pagination"]["has_next"] is False


@pytest.mark.asyncio
async def test_list_product_attributes_page_beyond_total(
    client: AsyncClient,
    db_session,
) -> None:
    suffix = uuid.uuid4().hex[:8]

    db_session.add(
        ProductAttribute(
            id=uuid.uuid4(),
            name=f"Page Boundary {suffix}",
            slug=f"page-boundary-{suffix}",
            data_type=AttributeDataType.TEXT,
        )
    )
    await db_session.commit()

    response = await client.get(
        "/api/v1/admin/catalog/attributes",
        params={
            "page": 999,
            "page_size": 10,
            "search": suffix,
        },
    )

    assert response.status_code == 200, response.json()

    result = response.json()

    assert result["items"] == []
    assert result["pagination"]["total_items"] == 1
    assert result["pagination"]["has_next"] is False


@pytest.mark.asyncio
async def test_list_product_attributes_rejects_invalid_data_type(
    client: AsyncClient,
) -> None:
    response = await client.get(
        "/api/v1/admin/catalog/attributes",
        params={"data_type": "invalid"},
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_list_product_attributes_rejects_empty_search(
    client: AsyncClient,
) -> None:
    response = await client.get(
        "/api/v1/admin/catalog/attributes",
        params={"search": ""},
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_list_product_attributes_rejects_long_search(
    client: AsyncClient,
) -> None:
    response = await client.get(
        "/api/v1/admin/catalog/attributes",
        params={"search": "a" * 151},
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_list_product_attributes_rejects_invalid_page(
    client: AsyncClient,
) -> None:
    response = await client.get(
        "/api/v1/admin/catalog/attributes",
        params={"page": 0},
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_list_product_attributes_rejects_invalid_page_size(
    client: AsyncClient,
) -> None:
    response = await client.get(
        "/api/v1/admin/catalog/attributes",
        params={"page_size": 0},
    )

    assert response.status_code == 422
