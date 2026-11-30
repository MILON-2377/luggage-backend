import uuid
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.catalog.models.product import Product
from app.modules.catalog.models.product_attribute import ProductAttribute
from app.modules.catalog.models.product_attribute_option import (
    ProductAttributeOption,
)
from app.modules.catalog.models.product_attribute_value import ProductAttributeValue

from .conftest import PRODUCTS_URL

pytestmark = pytest.mark.asyncio


def _url(product_id: uuid.UUID) -> str:
    return f"{PRODUCTS_URL}/{product_id}"


def _error_code(response) -> str:
    return response.json()["error"]["code"]


def _standard(attribute_id: uuid.UUID, value: str = "Nylon", **extra: Any) -> dict:
    return {"attribute_id": str(attribute_id), "value": value, **extra}


def _custom(name: str, value: str = "x", **extra: Any) -> dict:
    return {
        "is_custom": True,
        "custom_attribute_name": name,
        "value": value,
        **extra,
    }


async def _values(
    db_session: AsyncSession, product_id: uuid.UUID
) -> list[ProductAttributeValue]:
    db_session.expire_all()
    result = await db_session.execute(
        select(ProductAttributeValue)
        .where(ProductAttributeValue.product_id == product_id)
        .options(selectinload(ProductAttributeValue.selected_options))
    )
    return list(result.scalars().all())


class TestUpdateAttributeValuesSuccess:
    async def test_omitted_attribute_values_are_untouched(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
        warranty_value: ProductAttributeValue,
    ) -> None:
        product_id = product.id

        response = await client.patch(_url(product_id), json={"name": "Renamed"})

        assert response.status_code == 200
        assert len(await _values(db_session, product_id)) == 1

    async def test_creates_standard_and_custom_values(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
        material_attribute: ProductAttribute,
        material_options: list[ProductAttributeOption],
    ) -> None:
        product_id = product.id

        response = await client.patch(
            _url(product_id),
            json={
                "attribute_values": [
                    _standard(
                        material_attribute.id,
                        selected_options=[
                            {"option_id": str(material_options[0].id)},
                        ],
                    ),
                    _custom("Warranty", "2 years", display_order=1),
                ]
            },
        )

        assert response.status_code == 200
        values = await _values(db_session, product_id)
        assert len(values) == 2
        assert {v.is_custom for v in values} == {True, False}

    async def test_updates_existing_value_by_id(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
        warranty_value: ProductAttributeValue,
    ) -> None:
        product_id, value_id = product.id, warranty_value.id

        response = await client.patch(
            _url(product_id),
            json={
                "attribute_values": [
                    {
                        **_custom("Warranty", "5 years", display_order=7),
                        "id": str(value_id),
                    }
                ]
            },
        )

        assert response.status_code == 200
        values = await _values(db_session, product_id)
        assert len(values) == 1
        assert values[0].id == value_id
        assert values[0].value == "5 years"
        assert values[0].display_order == 7

    async def test_missing_values_are_hard_deleted(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
        warranty_value: ProductAttributeValue,
        origin_value: ProductAttributeValue,
    ) -> None:
        product_id, keep_id = product.id, warranty_value.id

        response = await client.patch(
            _url(product_id),
            json={
                "attribute_values": [
                    {**_custom("Warranty", "2 years"), "id": str(keep_id)}
                ]
            },
        )

        assert response.status_code == 200
        values = await _values(db_session, product_id)
        assert [v.id for v in values] == [keep_id]

    async def test_empty_list_removes_all_values(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
        warranty_value: ProductAttributeValue,
        origin_value: ProductAttributeValue,
    ) -> None:
        product_id = product.id

        response = await client.patch(_url(product_id), json={"attribute_values": []})

        assert response.status_code == 200
        assert await _values(db_session, product_id) == []

    async def test_selected_options_are_diffed(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
        material_attribute: ProductAttribute,
        material_options: list[ProductAttributeOption],
        material_value: ProductAttributeValue,
    ) -> None:
        product_id, value_id = product.id, material_value.id
        attribute_id = material_attribute.id
        keep, add = material_options[1].id, material_options[2].id

        response = await client.patch(
            _url(product_id),
            json={
                "attribute_values": [
                    {
                        **_standard(
                            attribute_id,
                            "Leather, Polyester",
                            selected_options=[
                                {"option_id": str(keep)},
                                {"option_id": str(add)},
                            ],
                        ),
                        "id": str(value_id),
                    }
                ]
            },
        )

        assert response.status_code == 200
        values = await _values(db_session, product_id)
        assert {s.option_id for s in values[0].selected_options} == {keep, add}

    async def test_clears_selected_options(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
        material_attribute: ProductAttribute,
        material_value: ProductAttributeValue,
    ) -> None:
        product_id, value_id = product.id, material_value.id
        attribute_id = material_attribute.id

        response = await client.patch(
            _url(product_id),
            json={
                "attribute_values": [
                    {**_standard(attribute_id, "None"), "id": str(value_id)}
                ]
            },
        )

        assert response.status_code == 200
        values = await _values(db_session, product_id)
        assert values[0].selected_options == []

    async def test_swaps_custom_names(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
        warranty_value: ProductAttributeValue,
        origin_value: ProductAttributeValue,
    ) -> None:
        product_id = product.id
        warranty_id, origin_id = warranty_value.id, origin_value.id

        response = await client.patch(
            _url(product_id),
            json={
                "attribute_values": [
                    {**_custom("Origin", "2 years"), "id": str(warranty_id)},
                    {**_custom("Warranty", "Italy"), "id": str(origin_id)},
                ]
            },
        )

        assert response.status_code == 200
        by_id = {v.id: v for v in await _values(db_session, product_id)}
        assert by_id[warranty_id].custom_attribute_name == "Origin"
        assert by_id[origin_id].custom_attribute_name == "Warranty"

    async def test_replaces_value_for_same_attribute_without_id(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
        material_attribute: ProductAttribute,
        material_value: ProductAttributeValue,
    ) -> None:
        product_id, old_id = product.id, material_value.id
        attribute_id = material_attribute.id

        response = await client.patch(
            _url(product_id),
            json={"attribute_values": [_standard(attribute_id, "Replaced")]},
        )

        assert response.status_code == 200
        values = await _values(db_session, product_id)
        assert len(values) == 1
        assert values[0].id != old_id
        assert values[0].value == "Replaced"


class TestUpdateAttributeValuesBusinessRules:
    async def test_duplicate_value_id(
        self,
        client: AsyncClient,
        product: Product,
        warranty_value: ProductAttributeValue,
    ) -> None:
        value_id = warranty_value.id

        response = await client.patch(
            _url(product.id),
            json={
                "attribute_values": [
                    {**_custom("Warranty"), "id": str(value_id)},
                    {**_custom("Other"), "id": str(value_id)},
                ]
            },
        )

        assert response.status_code == 422
        assert _error_code(response) == "PRODUCT_DUPLICATE_ATTRIBUTE_VALUE_ID"

    async def test_unknown_value_id(
        self, client: AsyncClient, product: Product
    ) -> None:
        response = await client.patch(
            _url(product.id),
            json={
                "attribute_values": [{**_custom("Warranty"), "id": str(uuid.uuid4())}]
            },
        )

        assert response.status_code == 422
        assert _error_code(response) == "PRODUCT_ATTRIBUTE_VALUE_NOT_FOUND"

    async def test_value_id_of_another_product(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
        other_product: Product,
    ) -> None:
        foreign = ProductAttributeValue(
            id=uuid.uuid4(),
            product_id=other_product.id,
            value="x",
            is_custom=True,
            custom_attribute_name="Foreign",
        )
        db_session.add(foreign)
        await db_session.commit()
        foreign_id = foreign.id

        response = await client.patch(
            _url(product.id),
            json={"attribute_values": [{**_custom("Foreign"), "id": str(foreign_id)}]},
        )

        assert response.status_code == 422
        assert _error_code(response) == "PRODUCT_ATTRIBUTE_VALUE_NOT_FOUND"

    async def test_cannot_change_attribute_of_existing_value(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
        material_attribute: ProductAttribute,
        material_value: ProductAttributeValue,
    ) -> None:
        from tests.integrations.catalog.products.conftest import _create_attribute

        other = await _create_attribute(db_session, "Other", "other-attr", None)
        other_id, value_id = other.id, material_value.id

        response = await client.patch(
            _url(product.id),
            json={"attribute_values": [{**_standard(other_id), "id": str(value_id)}]},
        )

        assert response.status_code == 422
        assert _error_code(response) == "PRODUCT_ATTRIBUTE_VALUE_IMMUTABLE"

    async def test_cannot_change_is_custom_of_existing_value(
        self,
        client: AsyncClient,
        product: Product,
        warranty_value: ProductAttributeValue,
        material_attribute: ProductAttribute,
    ) -> None:
        value_id, attribute_id = warranty_value.id, material_attribute.id

        response = await client.patch(
            _url(product.id),
            json={
                "attribute_values": [{**_standard(attribute_id), "id": str(value_id)}]
            },
        )

        assert response.status_code == 422
        assert _error_code(response) == "PRODUCT_ATTRIBUTE_VALUE_IMMUTABLE"

    async def test_duplicate_attribute_in_payload(
        self,
        client: AsyncClient,
        product: Product,
        material_attribute: ProductAttribute,
    ) -> None:
        attribute_id = material_attribute.id

        response = await client.patch(
            _url(product.id),
            json={
                "attribute_values": [
                    _standard(attribute_id, "A"),
                    _standard(attribute_id, "B"),
                ]
            },
        )

        assert response.status_code == 422
        assert _error_code(response) == "PRODUCT_DUPLICATE_ATTRIBUTE_VALUE"

    async def test_duplicate_custom_name_in_payload(
        self, client: AsyncClient, product: Product
    ) -> None:
        response = await client.patch(
            _url(product.id),
            json={"attribute_values": [_custom("Warranty"), _custom("warranty")]},
        )

        assert response.status_code == 422
        assert _error_code(response) == "PRODUCT_DUPLICATE_CUSTOM_ATTRIBUTE_NAME"

    async def test_attribute_not_in_category(
        self,
        client: AsyncClient,
        product: Product,
        stray_attribute: ProductAttribute,
    ) -> None:
        response = await client.patch(
            _url(product.id),
            json={"attribute_values": [_standard(stray_attribute.id)]},
        )

        assert response.status_code == 422
        assert _error_code(response) == "PRODUCT_INVALID_CATEGORY_ATTRIBUTE"

    async def test_removing_required_attribute_is_rejected(
        self,
        client: AsyncClient,
        product: Product,
        required_attribute: ProductAttribute,
    ) -> None:
        response = await client.patch(_url(product.id), json={"attribute_values": []})

        assert response.status_code == 422
        assert _error_code(response) == "PRODUCT_MISSING_REQUIRED_ATTRIBUTE"

    async def test_option_from_another_attribute(
        self,
        client: AsyncClient,
        product: Product,
        material_attribute: ProductAttribute,
        foreign_option: ProductAttributeOption,
    ) -> None:
        attribute_id, option_id = material_attribute.id, foreign_option.id

        response = await client.patch(
            _url(product.id),
            json={
                "attribute_values": [
                    _standard(
                        attribute_id,
                        selected_options=[{"option_id": str(option_id)}],
                    )
                ]
            },
        )

        assert response.status_code == 422
        assert _error_code(response) == "PRODUCT_INVALID_ATTRIBUTE_OPTION"

    async def test_unknown_option(
        self,
        client: AsyncClient,
        product: Product,
        material_attribute: ProductAttribute,
    ) -> None:
        attribute_id = material_attribute.id

        response = await client.patch(
            _url(product.id),
            json={
                "attribute_values": [
                    _standard(
                        attribute_id,
                        selected_options=[{"option_id": str(uuid.uuid4())}],
                    )
                ]
            },
        )

        assert response.status_code == 422
        assert _error_code(response) == "PRODUCT_INVALID_ATTRIBUTE_OPTION"

    async def test_failed_request_changes_nothing(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
        warranty_value: ProductAttributeValue,
        stray_attribute: ProductAttribute,
    ) -> None:
        product_id = product.id
        stray_id = stray_attribute.id

        response = await client.patch(
            _url(product_id),
            json={
                "name": "Should Not Persist",
                "attribute_values": [_standard(stray_id)],
            },
        )

        assert response.status_code == 422
        db_session.expire_all()
        stored = (
            await db_session.execute(select(Product).where(Product.id == product_id))
        ).scalar_one()
        assert stored.name == "Edit Me"
        assert len(await _values(db_session, product_id)) == 1


class TestUpdateAttributeValuesRequestValidation:
    async def test_null_attribute_values_is_rejected(
        self, client: AsyncClient, product: Product
    ) -> None:
        response = await client.patch(_url(product.id), json={"attribute_values": None})

        assert response.status_code == 422

    async def test_too_many_attribute_values(
        self, client: AsyncClient, product: Product
    ) -> None:
        items = [_custom(f"Name {i}") for i in range(101)]

        response = await client.patch(
            _url(product.id), json={"attribute_values": items}
        )

        assert response.status_code == 422

    @pytest.mark.parametrize(
        "item",
        [
            {"value": "x"},
            {"is_custom": True, "value": "x"},
            {"is_custom": True, "custom_attribute_name": "N", "value": ""},
            {
                "id": "not-a-uuid",
                "is_custom": True,
                "custom_attribute_name": "N",
                "value": "x",
            },
            {
                "is_custom": True,
                "custom_attribute_name": "N",
                "value": "x",
                "unexpected": 1,
            },
        ],
    )
    async def test_invalid_item(
        self, client: AsyncClient, product: Product, item: dict[str, Any]
    ) -> None:
        response = await client.patch(
            _url(product.id), json={"attribute_values": [item]}
        )

        assert response.status_code == 422
