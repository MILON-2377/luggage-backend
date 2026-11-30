import uuid
from collections.abc import Callable
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.catalog.models.product import Product
from app.modules.catalog.models.product_attribute import ProductAttribute
from app.modules.catalog.models.product_attribute_option import (
    ProductAttributeOption,
)
from app.modules.catalog.models.product_attribute_value import ProductAttributeValue
from app.modules.catalog.models.product_variant import ProductVariant
from app.modules.media.models.media_asset import MediaAsset

from .conftest import PRODUCTS_URL

pytestmark = pytest.mark.asyncio

PayloadFactory = Callable[..., dict[str, Any]]


async def _count(db_session: AsyncSession, model: type) -> int:
    result = await db_session.execute(select(func.count()).select_from(model))
    return result.scalar_one()


def _error_code(response) -> str:
    return response.json()["error"]["code"]


class TestCreateProductSuccess:
    async def test_creates_minimal_product(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product_payload: PayloadFactory,
    ) -> None:
        payload = product_payload(name="Urban Backpack")

        response = await client.post(PRODUCTS_URL, json=payload)

        assert response.status_code == 201
        body = response.json()
        assert body["product_code"] == payload["product_code"]
        assert body["name"] == "Urban Backpack"
        assert body["slug"] == "urban-backpack"
        assert body["status"] == "draft"
        assert body["category_id"] == payload["category_id"]

        product = (
            await db_session.execute(
                select(Product).where(Product.id == uuid.UUID(body["product_id"]))
            )
        ).scalar_one()
        assert product.slug == "urban-backpack"
        assert product.minimum_order_quantity == 10

    async def test_slug_is_generated_from_name(
        self,
        client: AsyncClient,
        product_payload: PayloadFactory,
    ) -> None:
        response = await client.post(
            PRODUCTS_URL,
            json=product_payload(name="  Café  Trolley & Bag #1 "),
        )

        assert response.status_code == 201
        assert response.json()["slug"] == "cafe-trolley-bag-1"

    async def test_same_name_gets_unique_suffixed_slug(
        self,
        client: AsyncClient,
        product_payload: PayloadFactory,
    ) -> None:
        first = await client.post(
            PRODUCTS_URL,
            json=product_payload(name="Duffel Bag"),
        )
        second = await client.post(
            PRODUCTS_URL,
            json=product_payload(name="Duffel Bag"),
        )

        assert first.status_code == 201
        assert second.status_code == 201
        assert first.json()["slug"] == "duffel-bag"
        assert second.json()["slug"] != "duffel-bag"
        assert second.json()["slug"].startswith("duffel-bag-")

    async def test_creates_full_product_with_children(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product_payload: PayloadFactory,
        material_attribute: ProductAttribute,
        material_options: list[ProductAttributeOption],
        required_attribute: ProductAttribute,
        ready_media_asset: MediaAsset,
    ) -> None:
        payload = product_payload(
            starting_price="25.50",
            currency="USD",
            attribute_values=[
                {
                    "attribute_id": str(material_attribute.id),
                    "value": "Nylon",
                    "selected_options": [
                        {"option_id": str(material_options[0].id)},
                    ],
                    "display_order": 0,
                },
                {
                    "attribute_id": str(required_attribute.id),
                    "value": "40L",
                    "display_order": 1,
                },
                {
                    "is_custom": True,
                    "value": "2 years",
                    "custom_attribute_name": "Warranty",
                    "display_order": 2,
                },
            ],
            variants=[
                {
                    "sku": "BAG-RED-L",
                    "name": "Red Large",
                    "variant_type": "color",
                    "variant_value": "red",
                    "additional_price": "2.00",
                    "currency": "USD",
                    "display_order": 0,
                },
                {
                    "sku": "BAG-BLUE-L",
                    "name": "Blue Large",
                    "variant_type": "color",
                    "variant_value": "blue",
                    "display_order": 1,
                },
            ],
            media=[
                {
                    "media_asset_id": str(ready_media_asset.id),
                    "media_role": "primary",
                    "display_order": 0,
                }
            ],
        )

        response = await client.post(PRODUCTS_URL, json=payload)

        assert response.status_code == 201
        product_id = uuid.UUID(response.json()["product_id"])

        product = (
            await db_session.execute(
                select(Product)
                .where(Product.id == product_id)
                .options(
                    selectinload(Product.attribute_values),
                    selectinload(Product.variants),
                    selectinload(Product.media),
                )
            )
        ).scalar_one()

        assert len(product.attribute_values) == 3
        assert {v.sku for v in product.variants} == {"BAG-RED-L", "BAG-BLUE-L"}
        assert len(product.media) == 1
        assert product.media[0].media_asset_id == ready_media_asset.id

        custom = next(v for v in product.attribute_values if v.is_custom)
        assert custom.attribute_id is None
        assert custom.option_id is None
        assert custom.custom_attribute_name == "Warranty"

    async def test_multi_select_options_are_stored(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product_payload: PayloadFactory,
        material_attribute: ProductAttribute,
        material_options: list[ProductAttributeOption],
    ) -> None:
        payload = product_payload(
            attribute_values=[
                {
                    "attribute_id": str(material_attribute.id),
                    "value": "Nylon, Leather",
                    "selected_options": [
                        {"option_id": str(material_options[0].id)},
                        {"option_id": str(material_options[1].id)},
                    ],
                }
            ],
        )

        response = await client.post(PRODUCTS_URL, json=payload)

        assert response.status_code == 201
        product = (
            await db_session.execute(
                select(Product)
                .where(Product.id == uuid.UUID(response.json()["product_id"]))
                .options(
                    selectinload(Product.attribute_values).selectinload(
                        ProductAttributeValue.selected_options
                    )
                )
            )
        ).scalar_one()
        selected = product.attribute_values[0].selected_options
        assert {item.option_id for item in selected} == {
            material_options[0].id,
            material_options[1].id,
        }


class TestCreateProductBusinessRules:
    async def test_category_not_found(
        self,
        client: AsyncClient,
        product_payload: PayloadFactory,
    ) -> None:
        response = await client.post(
            PRODUCTS_URL,
            json=product_payload(category_id=str(uuid.uuid4())),
        )

        assert response.status_code == 404

    async def test_duplicate_product_code(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product_payload: PayloadFactory,
    ) -> None:
        payload = product_payload(product_code="DUP-001")
        first = await client.post(PRODUCTS_URL, json=payload)
        second = await client.post(
            PRODUCTS_URL,
            json={**payload, "name": "Another Name"},
        )

        assert first.status_code == 201
        assert second.status_code == 409
        assert await _count(db_session, Product) == 1

    async def test_product_code_is_case_insensitive(
        self,
        client: AsyncClient,
        product_payload: PayloadFactory,
    ) -> None:
        await client.post(PRODUCTS_URL, json=product_payload(product_code="abc-1"))
        response = await client.post(
            PRODUCTS_URL,
            json=product_payload(product_code="ABC-1"),
        )

        assert response.status_code == 409

    async def test_duplicate_sku_inside_payload(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product_payload: PayloadFactory,
    ) -> None:
        variant = {
            "sku": "SKU-1",
            "name": "V",
            "variant_type": "color",
            "variant_value": "red",
        }
        payload = product_payload(
            variants=[variant, {**variant, "sku": "sku-1", "variant_value": "blue"}],
        )

        response = await client.post(PRODUCTS_URL, json=payload)

        assert response.status_code == 422
        assert _error_code(response) == "PRODUCT_DUPLICATE_VARIANT_SKU"
        assert await _count(db_session, Product) == 0

    async def test_sku_already_used_by_another_product(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product_payload: PayloadFactory,
    ) -> None:
        variant = {
            "sku": "SKU-TAKEN",
            "name": "V",
            "variant_type": "color",
            "variant_value": "red",
        }
        first = await client.post(
            PRODUCTS_URL,
            json=product_payload(variants=[variant]),
        )
        second = await client.post(
            PRODUCTS_URL,
            json=product_payload(variants=[{**variant, "sku": "sku-taken"}]),
        )

        assert first.status_code == 201
        assert second.status_code == 409
        assert await _count(db_session, ProductVariant) == 1
        assert await _count(db_session, Product) == 1

    async def test_attribute_not_in_category(
        self,
        client: AsyncClient,
        product_payload: PayloadFactory,
        stray_attribute: ProductAttribute,
    ) -> None:
        response = await client.post(
            PRODUCTS_URL,
            json=product_payload(
                attribute_values=[
                    {"attribute_id": str(stray_attribute.id), "value": "x"},
                ],
            ),
        )

        assert response.status_code == 422
        assert _error_code(response) == "PRODUCT_INVALID_CATEGORY_ATTRIBUTE"

    async def test_missing_required_attribute(
        self,
        client: AsyncClient,
        product_payload: PayloadFactory,
        required_attribute: ProductAttribute,
    ) -> None:
        response = await client.post(PRODUCTS_URL, json=product_payload())

        assert response.status_code in (400, 422)

    async def test_required_attribute_provided_succeeds(
        self,
        client: AsyncClient,
        product_payload: PayloadFactory,
        required_attribute: ProductAttribute,
    ) -> None:
        response = await client.post(
            PRODUCTS_URL,
            json=product_payload(
                attribute_values=[
                    {"attribute_id": str(required_attribute.id), "value": "40L"},
                ],
            ),
        )

        assert response.status_code == 201

    async def test_duplicate_attribute_value(
        self,
        client: AsyncClient,
        product_payload: PayloadFactory,
        material_attribute: ProductAttribute,
    ) -> None:
        item = {"attribute_id": str(material_attribute.id), "value": "Nylon"}

        response = await client.post(
            PRODUCTS_URL,
            json=product_payload(attribute_values=[item, {**item, "value": "Leather"}]),
        )

        assert response.status_code in (400, 409, 422)

    async def test_option_from_another_attribute(
        self,
        client: AsyncClient,
        product_payload: PayloadFactory,
        material_attribute: ProductAttribute,
        foreign_option: ProductAttributeOption,
    ) -> None:
        response = await client.post(
            PRODUCTS_URL,
            json=product_payload(
                attribute_values=[
                    {
                        "attribute_id": str(material_attribute.id),
                        "value": "Black",
                        "selected_options": [
                            {"option_id": str(foreign_option.id)},
                        ],
                    }
                ],
            ),
        )

        assert response.status_code == 422
        assert _error_code(response) == "PRODUCT_INVALID_ATTRIBUTE_OPTION"

    async def test_unknown_option_id(
        self,
        client: AsyncClient,
        product_payload: PayloadFactory,
        material_attribute: ProductAttribute,
    ) -> None:
        response = await client.post(
            PRODUCTS_URL,
            json=product_payload(
                attribute_values=[
                    {
                        "attribute_id": str(material_attribute.id),
                        "value": "Ghost",
                        "selected_options": [{"option_id": str(uuid.uuid4())}],
                    }
                ],
            ),
        )

        assert response.status_code in (400, 422)

    async def test_duplicate_selected_option(
        self,
        client: AsyncClient,
        product_payload: PayloadFactory,
        material_attribute: ProductAttribute,
        material_options: list[ProductAttributeOption],
    ) -> None:
        option_id = str(material_options[0].id)

        response = await client.post(
            PRODUCTS_URL,
            json=product_payload(
                attribute_values=[
                    {
                        "attribute_id": str(material_attribute.id),
                        "value": "Nylon",
                        "selected_options": [
                            {"option_id": option_id},
                            {"option_id": option_id},
                        ],
                    }
                ],
            ),
        )

        assert response.status_code in (400, 422)

    async def test_duplicate_media_asset(
        self,
        client: AsyncClient,
        product_payload: PayloadFactory,
        ready_media_asset: MediaAsset,
    ) -> None:
        media = {
            "media_asset_id": str(ready_media_asset.id),
            "media_role": "primary",
        }

        response = await client.post(
            PRODUCTS_URL,
            json=product_payload(media=[media, {**media, "media_role": "gallery"}]),
        )

        assert response.status_code in (400, 409, 422)

    async def test_media_asset_not_found(
        self,
        client: AsyncClient,
        product_payload: PayloadFactory,
    ) -> None:
        response = await client.post(
            PRODUCTS_URL,
            json=product_payload(
                media=[
                    {
                        "media_asset_id": str(uuid.uuid4()),
                        "media_role": "primary",
                    }
                ],
            ),
        )

        assert response.status_code in (400, 404, 422)

    async def test_media_asset_not_ready(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product_payload: PayloadFactory,
        pending_media_asset: MediaAsset,
    ) -> None:
        response = await client.post(
            PRODUCTS_URL,
            json=product_payload(
                media=[
                    {
                        "media_asset_id": str(pending_media_asset.id),
                        "media_role": "primary",
                    }
                ],
            ),
        )

        assert response.status_code in (400, 409, 422)
        assert await _count(db_session, Product) == 0

    async def test_failed_request_persists_nothing(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product_payload: PayloadFactory,
    ) -> None:
        response = await client.post(
            PRODUCTS_URL,
            json=product_payload(
                variants=[
                    {
                        "sku": "ROLLBACK-1",
                        "name": "V",
                        "variant_type": "color",
                        "variant_value": "red",
                    }
                ],
                media=[
                    {
                        "media_asset_id": str(uuid.uuid4()),
                        "media_role": "primary",
                    }
                ],
            ),
        )

        assert response.status_code >= 400
        assert await _count(db_session, Product) == 0
        assert await _count(db_session, ProductVariant) == 0

    async def test_duplicate_custom_attribute_name_inside_payload(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product_payload: PayloadFactory,
    ) -> None:
        item = {"is_custom": True, "value": "x", "custom_attribute_name": "Warranty"}

        response = await client.post(
            PRODUCTS_URL,
            json=product_payload(
                attribute_values=[item, {**item, "custom_attribute_name": "warranty"}]
            ),
        )

        assert response.status_code == 422
        assert _error_code(response) == "PRODUCT_DUPLICATE_CUSTOM_ATTRIBUTE_NAME"
        assert await _count(db_session, Product) == 0

    async def test_duplicate_variant_type_value_inside_payload(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product_payload: PayloadFactory,
    ) -> None:
        base = {"name": "V", "variant_type": "color"}
        response = await client.post(
            PRODUCTS_URL,
            json=product_payload(
                variants=[
                    {**base, "sku": "DUP-1", "variant_value": "Red"},
                    {**base, "sku": "DUP-2", "variant_value": "red"},
                ]
            ),
        )

        assert response.status_code == 422
        assert _error_code(response) == "PRODUCT_DUPLICATE_VARIANT_OPTION"
        assert await _count(db_session, Product) == 0


class TestCreateProductRequestValidation:
    async def test_client_sent_slug_is_rejected(
        self,
        client: AsyncClient,
        product_payload: PayloadFactory,
    ) -> None:
        response = await client.post(
            PRODUCTS_URL,
            json=product_payload(slug="my-own-slug"),
        )

        assert response.status_code == 422

    @pytest.mark.parametrize(
        "missing_field",
        ["category_id", "product_code", "name"],
    )
    async def test_required_fields(
        self,
        client: AsyncClient,
        product_payload: PayloadFactory,
        missing_field: str,
    ) -> None:
        payload = product_payload()
        payload.pop(missing_field)

        response = await client.post(PRODUCTS_URL, json=payload)

        assert response.status_code == 422

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("name", ""),
            ("name", "   "),
            ("name", "x" * 151),
            ("product_code", ""),
            ("product_code", "x" * 101),
            ("short_description", "x" * 501),
            ("minimum_order_quantity", 0),
            ("minimum_order_quantity", -1),
            ("display_order", -1),
            ("starting_price", "-1"),
            ("starting_price", "1.234"),
            ("currency", "usd"),
            ("currency", "US"),
            ("category_id", "not-a-uuid"),
        ],
    )
    async def test_invalid_field_values(
        self,
        client: AsyncClient,
        product_payload: PayloadFactory,
        field: str,
        value: Any,
    ) -> None:
        payload = product_payload(**{field: value})
        if field == "starting_price":
            payload["currency"] = "USD"

        response = await client.post(PRODUCTS_URL, json=payload)

        assert response.status_code == 422

    async def test_starting_price_requires_currency(
        self,
        client: AsyncClient,
        product_payload: PayloadFactory,
    ) -> None:
        response = await client.post(
            PRODUCTS_URL,
            json=product_payload(starting_price="10.00"),
        )

        assert response.status_code == 422

    async def test_unknown_field_is_rejected(
        self,
        client: AsyncClient,
        product_payload: PayloadFactory,
    ) -> None:
        response = await client.post(
            PRODUCTS_URL,
            json=product_payload(unexpected="value"),
        )

        assert response.status_code == 422

    async def test_custom_value_with_attribute_id_is_rejected(
        self,
        client: AsyncClient,
        product_payload: PayloadFactory,
        material_attribute: ProductAttribute,
    ) -> None:
        response = await client.post(
            PRODUCTS_URL,
            json=product_payload(
                attribute_values=[
                    {
                        "attribute_id": str(material_attribute.id),
                        "is_custom": True,
                        "value": "x",
                        "custom_attribute_name": "Name",
                    }
                ],
            ),
        )

        assert response.status_code == 422

    async def test_custom_value_without_name_is_rejected(
        self,
        client: AsyncClient,
        product_payload: PayloadFactory,
    ) -> None:
        response = await client.post(
            PRODUCTS_URL,
            json=product_payload(
                attribute_values=[{"is_custom": True, "value": "x"}],
            ),
        )

        assert response.status_code == 422

    async def test_non_custom_value_without_attribute_id_is_rejected(
        self,
        client: AsyncClient,
        product_payload: PayloadFactory,
    ) -> None:
        response = await client.post(
            PRODUCTS_URL,
            json=product_payload(attribute_values=[{"value": "x"}]),
        )

        assert response.status_code == 422

    async def test_option_id_and_selected_options_together_is_rejected(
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
                    {
                        "attribute_id": str(material_attribute.id),
                        "value": "Nylon",
                        "option_id": str(material_options[0].id),
                        "selected_options": [
                            {"option_id": str(material_options[1].id)},
                        ],
                    }
                ],
            ),
        )

        assert response.status_code == 422

    @pytest.mark.parametrize(
        "variant_override",
        [
            {"sku": ""},
            {"variant_type": "Color Type"},
            {"additional_price": "-1.00"},
            {"additional_price": "5.00"},
            {"currency": "usd"},
        ],
    )
    async def test_invalid_variant(
        self,
        client: AsyncClient,
        product_payload: PayloadFactory,
        variant_override: dict[str, Any],
    ) -> None:
        variant = {
            "sku": "SKU-OK",
            "name": "Variant",
            "variant_type": "color",
            "variant_value": "red",
            **variant_override,
        }

        response = await client.post(
            PRODUCTS_URL,
            json=product_payload(variants=[variant]),
        )

        assert response.status_code == 422

    async def test_invalid_media_role(
        self,
        client: AsyncClient,
        product_payload: PayloadFactory,
        ready_media_asset: MediaAsset,
    ) -> None:
        response = await client.post(
            PRODUCTS_URL,
            json=product_payload(
                media=[
                    {
                        "media_asset_id": str(ready_media_asset.id),
                        "media_role": "not-a-role",
                    }
                ],
            ),
        )

        assert response.status_code == 422

    async def test_too_many_variants(
        self,
        client: AsyncClient,
        product_payload: PayloadFactory,
    ) -> None:
        variants = [
            {
                "sku": f"SKU-{index}",
                "name": "V",
                "variant_type": "size",
                "variant_value": str(index),
            }
            for index in range(201)
        ]

        response = await client.post(
            PRODUCTS_URL,
            json=product_payload(variants=variants),
        )

        assert response.status_code == 422
