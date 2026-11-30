import uuid
from collections.abc import Callable
from typing import Any

import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.catalog.enums import AttributeDataType
from app.modules.catalog.models.product import Product
from app.modules.catalog.models.product_attribute import ProductAttribute
from app.modules.catalog.models.product_attribute_option import (
    ProductAttributeOption,
)
from app.modules.catalog.models.product_category import ProductCategory

from .conftest import PRODUCTS_URL, _create_attribute

pytestmark = pytest.mark.asyncio

PayloadFactory = Callable[..., dict[str, Any]]
USAGE_CODE = "PRODUCT_INVALID_ATTRIBUTE_OPTION_USAGE"


def _url(product_id: uuid.UUID) -> str:
    return f"{PRODUCTS_URL}/{product_id}"


def _error_code(response) -> str:
    return response.json()["error"]["code"]


def _value(attribute_id: uuid.UUID, **extra: Any) -> dict[str, Any]:
    return {"attribute_id": str(attribute_id), "value": "x", **extra}


def _selected(*option_ids: uuid.UUID) -> list[dict[str, str]]:
    return [{"option_id": str(option_id)} for option_id in option_ids]


@pytest_asyncio.fixture
async def select_attribute(
    db_session: AsyncSession,
    category: ProductCategory,
) -> ProductAttribute:
    return await _create_attribute(
        db_session,
        "Finish",
        "finish",
        category,
        data_type=AttributeDataType.SELECT,
    )


@pytest_asyncio.fixture
async def select_options(
    db_session: AsyncSession,
    select_attribute: ProductAttribute,
) -> list[ProductAttributeOption]:
    options = [
        ProductAttributeOption(
            id=uuid.uuid4(),
            attribute_id=select_attribute.id,
            label=label,
            value=label.lower(),
            display_order=index,
        )
        for index, label in enumerate(["Matte", "Glossy"])
    ]
    db_session.add_all(options)
    await db_session.commit()
    return options


@pytest_asyncio.fixture
async def text_attribute(
    db_session: AsyncSession,
    category: ProductCategory,
) -> ProductAttribute:
    return await _create_attribute(
        db_session,
        "Note",
        "note",
        category,
        data_type=AttributeDataType.TEXT,
    )


class TestCreateOptionUsage:
    async def test_select_with_option_id_succeeds(
        self,
        client: AsyncClient,
        product_payload: PayloadFactory,
        select_attribute: ProductAttribute,
        select_options: list[ProductAttributeOption],
    ) -> None:
        response = await client.post(
            PRODUCTS_URL,
            json=product_payload(
                attribute_values=[
                    _value(select_attribute.id, option_id=str(select_options[0].id))
                ]
            ),
        )

        assert response.status_code == 201

    async def test_select_with_one_selected_option_succeeds(
        self,
        client: AsyncClient,
        product_payload: PayloadFactory,
        select_attribute: ProductAttribute,
        select_options: list[ProductAttributeOption],
    ) -> None:
        response = await client.post(
            PRODUCTS_URL,
            json=product_payload(
                attribute_values=[
                    _value(
                        select_attribute.id,
                        selected_options=_selected(select_options[0].id),
                    )
                ]
            ),
        )

        assert response.status_code == 201

    async def test_select_without_option_succeeds(
        self,
        client: AsyncClient,
        product_payload: PayloadFactory,
        select_attribute: ProductAttribute,
    ) -> None:
        response = await client.post(
            PRODUCTS_URL,
            json=product_payload(attribute_values=[_value(select_attribute.id)]),
        )

        assert response.status_code == 201

    async def test_select_with_two_selected_options_is_rejected(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product_payload: PayloadFactory,
        select_attribute: ProductAttribute,
        select_options: list[ProductAttributeOption],
    ) -> None:
        response = await client.post(
            PRODUCTS_URL,
            json=product_payload(
                attribute_values=[
                    _value(
                        select_attribute.id,
                        selected_options=_selected(
                            select_options[0].id, select_options[1].id
                        ),
                    )
                ]
            ),
        )

        assert response.status_code == 422
        assert _error_code(response) == USAGE_CODE
        assert response.json()["error"]["details"]["data_type"] == "select"
        count = (await db_session.execute(select(Product))).scalars().all()
        assert count == []

    async def test_multi_select_with_option_id_is_rejected(
        self,
        client: AsyncClient,
        product_payload: PayloadFactory,
        material_attribute: ProductAttribute,
        material_options: list[ProductAttributeOption],
    ) -> None:
        response = await client.post(
            PRODUCTS_URL,
            json=product_payload(
                attribute_values=[
                    _value(material_attribute.id, option_id=str(material_options[0].id))
                ]
            ),
        )

        assert response.status_code == 422
        assert _error_code(response) == USAGE_CODE
        assert response.json()["error"]["details"]["data_type"] == "multi_select"

    async def test_multi_select_with_many_selected_options_succeeds(
        self,
        client: AsyncClient,
        product_payload: PayloadFactory,
        material_attribute: ProductAttribute,
        material_options: list[ProductAttributeOption],
    ) -> None:
        response = await client.post(
            PRODUCTS_URL,
            json=product_payload(
                attribute_values=[
                    _value(
                        material_attribute.id,
                        selected_options=_selected(
                            material_options[0].id, material_options[1].id
                        ),
                    )
                ]
            ),
        )

        assert response.status_code == 201

    async def test_text_without_options_succeeds(
        self,
        client: AsyncClient,
        product_payload: PayloadFactory,
        text_attribute: ProductAttribute,
    ) -> None:
        response = await client.post(
            PRODUCTS_URL,
            json=product_payload(attribute_values=[_value(text_attribute.id)]),
        )

        assert response.status_code == 201

    async def test_text_with_option_id_is_rejected(
        self,
        client: AsyncClient,
        product_payload: PayloadFactory,
        text_attribute: ProductAttribute,
        select_options: list[ProductAttributeOption],
    ) -> None:
        response = await client.post(
            PRODUCTS_URL,
            json=product_payload(
                attribute_values=[
                    _value(text_attribute.id, option_id=str(select_options[0].id))
                ]
            ),
        )

        assert response.status_code == 422
        assert _error_code(response) == USAGE_CODE
        assert response.json()["error"]["details"]["data_type"] == "text"

    async def test_text_with_selected_options_is_rejected(
        self,
        client: AsyncClient,
        product_payload: PayloadFactory,
        text_attribute: ProductAttribute,
        select_options: list[ProductAttributeOption],
    ) -> None:
        response = await client.post(
            PRODUCTS_URL,
            json=product_payload(
                attribute_values=[
                    _value(
                        text_attribute.id,
                        selected_options=_selected(select_options[0].id),
                    )
                ]
            ),
        )

        assert response.status_code == 422
        assert _error_code(response) == USAGE_CODE


class TestUpdateOptionUsage:
    async def test_select_with_option_id_succeeds(
        self,
        client: AsyncClient,
        product: Product,
        select_attribute: ProductAttribute,
        select_options: list[ProductAttributeOption],
    ) -> None:
        response = await client.patch(
            _url(product.id),
            json={
                "attribute_values": [
                    _value(select_attribute.id, option_id=str(select_options[0].id))
                ]
            },
        )

        assert response.status_code == 200

    async def test_select_with_two_selected_options_is_rejected(
        self,
        client: AsyncClient,
        product: Product,
        select_attribute: ProductAttribute,
        select_options: list[ProductAttributeOption],
    ) -> None:
        response = await client.patch(
            _url(product.id),
            json={
                "attribute_values": [
                    _value(
                        select_attribute.id,
                        selected_options=_selected(
                            select_options[0].id, select_options[1].id
                        ),
                    )
                ]
            },
        )

        assert response.status_code == 422
        assert _error_code(response) == USAGE_CODE

    async def test_multi_select_with_option_id_is_rejected(
        self,
        client: AsyncClient,
        product: Product,
        material_attribute: ProductAttribute,
        material_options: list[ProductAttributeOption],
    ) -> None:
        response = await client.patch(
            _url(product.id),
            json={
                "attribute_values": [
                    _value(material_attribute.id, option_id=str(material_options[0].id))
                ]
            },
        )

        assert response.status_code == 422
        assert _error_code(response) == USAGE_CODE

    async def test_text_with_option_id_is_rejected(
        self,
        client: AsyncClient,
        product: Product,
        text_attribute: ProductAttribute,
        select_options: list[ProductAttributeOption],
    ) -> None:
        response = await client.patch(
            _url(product.id),
            json={
                "attribute_values": [
                    _value(text_attribute.id, option_id=str(select_options[0].id))
                ]
            },
        )

        assert response.status_code == 422
        assert _error_code(response) == USAGE_CODE

    async def test_text_with_selected_options_is_rejected(
        self,
        client: AsyncClient,
        product: Product,
        text_attribute: ProductAttribute,
        select_options: list[ProductAttributeOption],
    ) -> None:
        response = await client.patch(
            _url(product.id),
            json={
                "attribute_values": [
                    _value(
                        text_attribute.id,
                        selected_options=_selected(select_options[0].id),
                    )
                ]
            },
        )

        assert response.status_code == 422
        assert _error_code(response) == USAGE_CODE

    async def test_text_without_options_succeeds(
        self,
        client: AsyncClient,
        product: Product,
        text_attribute: ProductAttribute,
    ) -> None:
        response = await client.patch(
            _url(product.id),
            json={"attribute_values": [_value(text_attribute.id)]},
        )

        assert response.status_code == 200


class TestUpdatedAt:
    async def test_child_only_update_bumps_updated_at(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
    ) -> None:
        product_id = product.id
        variants = {
            "variants": [
                {
                    "sku": "SKU-TS-1",
                    "name": "Timestamp",
                    "variant_type": "color",
                    "variant_value": "red",
                }
            ]
        }

        first = await client.patch(_url(product_id), json=variants)
        assert first.status_code == 200

        db_session.expire_all()
        before = (
            await db_session.execute(
                select(Product.updated_at).where(Product.id == product_id)
            )
        ).scalar_one()

        second = await client.patch(
            _url(product_id),
            json={"variants": [{**variants["variants"][0], "display_order": 5}]},
        )
        assert second.status_code == 200

        db_session.expire_all()
        after = (
            await db_session.execute(
                select(Product.updated_at).where(Product.id == product_id)
            )
        ).scalar_one()

        assert after > before