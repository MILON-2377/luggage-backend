import uuid
from datetime import UTC, datetime

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.catalog.models.product import Product
from app.modules.catalog.models.product_attribute import ProductAttribute
from app.modules.catalog.models.product_attribute_option import (
    ProductAttributeOption,
)
from app.modules.catalog.models.product_attribute_value import ProductAttributeValue
from app.modules.catalog.models.product_media import ProductMedia
from app.modules.catalog.models.product_variant import ProductVariant
from app.modules.media.models.media_asset import MediaAsset

from .conftest import PRODUCTS_URL, attach_original_file

pytestmark = pytest.mark.asyncio


def _url(product_id: uuid.UUID | str) -> str:
    return f"{PRODUCTS_URL}/{product_id}"


def _error_code(response) -> str:
    return response.json()["error"]["code"]


class TestGetProductSuccess:
    async def test_returns_scalar_fields_and_category(
        self,
        client: AsyncClient,
        product: Product,
    ) -> None:
        product_id, category_id = product.id, product.category_id

        response = await client.get(_url(product_id))

        assert response.status_code == 200
        body = response.json()
        assert body["product_id"] == str(product_id)
        assert body["product_code"] == "PC-EDIT-001"
        assert body["name"] == "Edit Me"
        assert body["slug"] == "edit-me"
        assert body["short_description"] == "Short"
        assert body["description"] == "Long description"
        assert float(body["starting_price"]) == 10.0
        assert body["currency"] == "USD"
        assert body["minimum_order_quantity"] == 5
        assert body["is_featured"] is False
        assert body["display_order"] == 3
        assert body["status"] == "draft"
        assert body["published_at"] is None
        assert body["created_at"] is not None
        assert body["updated_at"] is not None
        assert body["category"]["category_id"] == str(category_id)
        assert body["category"]["name"] == "Travel Bags"
        assert body["category"]["slug"] == "travel-bags"

    async def test_empty_collections(
        self,
        client: AsyncClient,
        other_product: Product,
    ) -> None:
        response = await client.get(_url(other_product.id))

        assert response.status_code == 200
        body = response.json()
        assert body["variants"] == []
        assert body["attribute_values"] == []
        assert body["media"] == []
        assert body["starting_price"] is None
        assert body["currency"] is None

    async def test_returns_variants_sorted_by_display_order(
        self,
        client: AsyncClient,
        product: Product,
        blue_variant: ProductVariant,
        red_variant: ProductVariant,
    ) -> None:
        response = await client.get(_url(product.id))

        assert response.status_code == 200
        variants = response.json()["variants"]
        assert [v["sku"] for v in variants] == ["SKU-RED", "SKU-BLUE"]
        assert variants[0]["variant_type"] == "color"
        assert variants[0]["variant_value"] == "red"
        assert float(variants[0]["additional_price"]) == 0.0
        assert variants[0]["status"] == "draft"

    async def test_soft_deleted_variants_are_excluded(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
        red_variant: ProductVariant,
        blue_variant: ProductVariant,
    ) -> None:
        product_id = product.id
        blue_variant.deleted_at = datetime.now(UTC)
        await db_session.commit()

        response = await client.get(_url(product_id))

        assert [v["sku"] for v in response.json()["variants"]] == ["SKU-RED"]

    async def test_returns_standard_attribute_value_with_options(
        self,
        client: AsyncClient,
        product: Product,
        material_attribute: ProductAttribute,
        material_options: list[ProductAttributeOption],
        material_value: ProductAttributeValue,
    ) -> None:
        attribute_id = material_attribute.id
        selected_ids = {material_options[0].id, material_options[1].id}

        response = await client.get(_url(product.id))

        assert response.status_code == 200
        values = response.json()["attribute_values"]
        assert len(values) == 1
        item = values[0]
        assert item["attribute_id"] == str(attribute_id)
        assert item["attribute_name"] == "Material"
        assert item["attribute_slug"] == "material"
        assert item["attribute_data_type"] == "select"
        assert item["is_custom"] is False
        assert item["value"] == "Nylon"
        assert item["option"] is None
        assert {o["option_id"] for o in item["selected_options"]} == {
            str(option_id) for option_id in selected_ids
        }
        labels = {o["label"] for o in item["selected_options"]}
        assert labels == {"Nylon", "Leather"}

    async def test_returns_custom_attribute_value(
        self,
        client: AsyncClient,
        product: Product,
        warranty_value: ProductAttributeValue,
    ) -> None:
        response = await client.get(_url(product.id))

        item = response.json()["attribute_values"][0]
        assert item["is_custom"] is True
        assert item["custom_attribute_name"] == "Warranty"
        assert item["value"] == "2 years"
        assert item["attribute_id"] is None
        assert item["attribute_name"] is None
        assert item["attribute_slug"] is None
        assert item["attribute_data_type"] is None
        assert item["selected_options"] == []

    async def test_attribute_values_sorted_by_display_order(
        self,
        client: AsyncClient,
        product: Product,
        origin_value: ProductAttributeValue,
        warranty_value: ProductAttributeValue,
    ) -> None:
        response = await client.get(_url(product.id))

        names = [
            v["custom_attribute_name"] for v in response.json()["attribute_values"]
        ]
        assert names == ["Warranty", "Origin"]

    async def test_media_without_file_has_null_url(
        self,
        client: AsyncClient,
        product: Product,
        primary_media: ProductMedia,
    ) -> None:
        media_id, asset_id = primary_media.id, primary_media.media_asset_id

        response = await client.get(_url(product.id))

        media = response.json()["media"]
        assert len(media) == 1
        assert media[0]["id"] == str(media_id)
        assert media[0]["media_asset_id"] == str(asset_id)
        assert media[0]["media_role"] == "primary"
        assert media[0]["url"] is None

    async def test_media_with_original_file_has_url(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
        primary_media: ProductMedia,
    ) -> None:
        product_id, asset_id = product.id, primary_media.media_asset_id
        await attach_original_file(db_session, asset_id, "https://cdn.test/bag.jpg")

        response = await client.get(_url(product_id))

        assert response.json()["media"][0]["url"] == "https://cdn.test/bag.jpg"

    async def test_non_ready_asset_is_listed_with_null_url(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
        pending_media_asset: MediaAsset,
    ) -> None:
        from .conftest import _make_media

        product_id, asset_id = product.id, pending_media_asset.id
        await _make_media(db_session, product_id, asset_id, "gallery")
        await attach_original_file(db_session, asset_id, "https://cdn.test/p.jpg")

        response = await client.get(_url(product_id))

        media = response.json()["media"]
        assert len(media) == 1
        assert media[0]["url"] is None

    async def test_media_sorted_by_role_then_display_order(
        self,
        client: AsyncClient,
        product: Product,
        primary_media: ProductMedia,
        gallery_media: ProductMedia,
    ) -> None:
        response = await client.get(_url(product.id))

        roles = [m["media_role"] for m in response.json()["media"]]
        assert roles == sorted(roles)

    async def test_does_not_leak_other_products_data(
        self,
        client: AsyncClient,
        product: Product,
        other_product: Product,
        foreign_variant: ProductVariant,
    ) -> None:
        response = await client.get(_url(product.id))

        assert response.json()["variants"] == []

    async def test_reflects_update_made_through_patch(
        self,
        client: AsyncClient,
        product: Product,
    ) -> None:
        product_id = product.id

        await client.patch(
            _url(product_id),
            json={
                "name": "Via Patch",
                "variants": [
                    {
                        "sku": "SKU-P",
                        "name": "V",
                        "variant_type": "size",
                        "variant_value": "m",
                    }
                ],
            },
        )
        response = await client.get(_url(product_id))

        body = response.json()
        assert body["name"] == "Via Patch"
        assert [v["sku"] for v in body["variants"]] == ["SKU-P"]


class TestGetProductNotFound:
    async def test_unknown_product(self, client: AsyncClient) -> None:
        response = await client.get(_url(uuid.uuid4()))

        assert response.status_code == 404
        assert _error_code(response) == "PRODUCT_NOT_FOUND"

    async def test_soft_deleted_product(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
    ) -> None:
        product_id = product.id
        product.deleted_at = datetime.now(UTC)
        await db_session.commit()

        response = await client.get(_url(product_id))

        assert response.status_code == 404
        assert _error_code(response) == "PRODUCT_NOT_FOUND"

    async def test_invalid_uuid(self, client: AsyncClient) -> None:
        response = await client.get(_url("not-a-uuid"))

        assert response.status_code == 422
