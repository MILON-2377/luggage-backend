import uuid
from datetime import UTC, datetime
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.catalog.models.product import Product
from app.modules.catalog.models.product_variant import ProductVariant

from .conftest import PRODUCTS_URL

pytestmark = pytest.mark.asyncio


def _url(product_id: uuid.UUID) -> str:
    return f"{PRODUCTS_URL}/{product_id}"


def _error_code(response) -> str:
    return response.json()["error"]["code"]


def _item(
    sku: str,
    variant_type: str = "color",
    variant_value: str = "red",
    **extra: Any,
) -> dict[str, Any]:
    return {
        "sku": sku,
        "name": f"{variant_type} {variant_value}",
        "variant_type": variant_type,
        "variant_value": variant_value,
        **extra,
    }


async def _active_variants(
    db_session: AsyncSession, product_id: uuid.UUID
) -> list[ProductVariant]:
    db_session.expire_all()
    result = await db_session.execute(
        select(ProductVariant).where(
            ProductVariant.product_id == product_id,
            ProductVariant.deleted_at.is_(None),
        )
    )
    return list(result.scalars().all())


class TestUpdateVariantsSuccess:
    async def test_omitted_variants_are_untouched(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
        red_variant: ProductVariant,
    ) -> None:
        response = await client.patch(_url(product.id), json={"name": "Renamed"})

        assert response.status_code == 200
        variants = await _active_variants(db_session, product.id)
        assert [v.sku for v in variants] == ["SKU-RED"]

    async def test_creates_new_variants(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
    ) -> None:
        response = await client.patch(
            _url(product.id),
            json={
                "variants": [
                    _item("SKU-A", "color", "red"),
                    _item("SKU-B", "size", "large", display_order=1),
                ]
            },
        )

        assert response.status_code == 200
        variants = await _active_variants(db_session, product.id)
        assert {v.sku for v in variants} == {"SKU-A", "SKU-B"}

    async def test_updates_existing_variant_by_id(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
        red_variant: ProductVariant,
    ) -> None:
        response = await client.patch(
            _url(product.id),
            json={
                "variants": [
                    {
                        **_item("SKU-RED-V2", "color", "crimson"),
                        "id": str(red_variant.id),
                        "additional_price": "3.00",
                        "currency": "USD",
                        "display_order": 4,
                        "status": "draft",
                    }
                ]
            },
        )

        assert response.status_code == 200
        variants = await _active_variants(db_session, product.id)
        assert len(variants) == 1
        assert variants[0].id == red_variant.id
        assert variants[0].sku == "SKU-RED-V2"
        assert variants[0].variant_value == "crimson"
        assert variants[0].additional_price == 3
        assert variants[0].display_order == 4

    async def test_missing_variants_are_soft_deleted(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
        red_variant: ProductVariant,
        blue_variant: ProductVariant,
    ) -> None:
        product_id, red_id, blue_id = product.id, red_variant.id, blue_variant.id

        response = await client.patch(
            _url(product_id),
            json={"variants": [{**_item("SKU-RED"), "id": str(red_id)}]},
        )

        assert response.status_code == 200
        variants = await _active_variants(db_session, product_id)
        assert [v.id for v in variants] == [red_id]

        db_session.expire_all()
        removed = (
            await db_session.execute(
                select(ProductVariant).where(ProductVariant.id == blue_id)
            )
        ).scalar_one()
        assert removed.deleted_at is not None

    async def test_empty_list_removes_all_variants(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
        red_variant: ProductVariant,
        blue_variant: ProductVariant,
    ) -> None:
        response = await client.patch(_url(product.id), json={"variants": []})

        assert response.status_code == 200
        assert await _active_variants(db_session, product.id) == []

    async def test_mixed_create_update_remove(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
        red_variant: ProductVariant,
        blue_variant: ProductVariant,
    ) -> None:
        response = await client.patch(
            _url(product.id),
            json={
                "variants": [
                    {
                        **_item("SKU-RED", "color", "red", display_order=9),
                        "id": str(red_variant.id),
                    },
                    _item("SKU-NEW", "size", "small"),
                ]
            },
        )

        assert response.status_code == 200
        variants = await _active_variants(db_session, product.id)
        assert {v.sku for v in variants} == {"SKU-RED", "SKU-NEW"}
        red = next(v for v in variants if v.id == red_variant.id)
        assert red.display_order == 9

    async def test_swaps_skus_between_variants(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
        red_variant: ProductVariant,
        blue_variant: ProductVariant,
    ) -> None:
        response = await client.patch(
            _url(product.id),
            json={
                "variants": [
                    {**_item("SKU-BLUE", "color", "red"), "id": str(red_variant.id)},
                    {**_item("SKU-RED", "color", "blue"), "id": str(blue_variant.id)},
                ]
            },
        )

        assert response.status_code == 200
        variants = {v.id: v for v in await _active_variants(db_session, product.id)}
        assert variants[red_variant.id].sku == "SKU-BLUE"
        assert variants[red_variant.id].variant_value == "red"
        assert variants[blue_variant.id].sku == "SKU-RED"
        assert variants[blue_variant.id].variant_value == "blue"

    async def test_swaps_type_value_pairs(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
        red_variant: ProductVariant,
        blue_variant: ProductVariant,
    ) -> None:
        response = await client.patch(
            _url(product.id),
            json={
                "variants": [
                    {**_item("SKU-RED", "color", "blue"), "id": str(red_variant.id)},
                    {**_item("SKU-BLUE", "color", "red"), "id": str(blue_variant.id)},
                ]
            },
        )

        assert response.status_code == 200
        variants = {v.id: v for v in await _active_variants(db_session, product.id)}
        assert variants[red_variant.id].variant_value == "blue"
        assert variants[blue_variant.id].variant_value == "red"

    async def test_sku_of_soft_deleted_variant_of_other_product_is_free(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
        foreign_variant: ProductVariant,
    ) -> None:
        foreign_variant.deleted_at = datetime.now(UTC)
        await db_session.commit()

        response = await client.patch(
            _url(product.id),
            json={"variants": [_item("SKU-FOREIGN")]},
        )

        assert response.status_code == 200

    async def test_keeping_own_sku_in_different_case(
        self,
        client: AsyncClient,
        product: Product,
        red_variant: ProductVariant,
    ) -> None:
        response = await client.patch(
            _url(product.id),
            json={"variants": [{**_item("sku-red"), "id": str(red_variant.id)}]},
        )

        assert response.status_code == 200

    async def test_variants_and_scalar_fields_together(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
    ) -> None:
        response = await client.patch(
            _url(product.id),
            json={"name": "Both", "variants": [_item("SKU-BOTH")]},
        )

        assert response.status_code == 200
        assert response.json()["name"] == "Both"
        variants = await _active_variants(db_session, product.id)
        assert [v.sku for v in variants] == ["SKU-BOTH"]

    async def test_reuses_sku_of_removed_variant(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
        red_variant: ProductVariant,
    ) -> None:
        product_id, red_id = product.id, red_variant.id

        response = await client.patch(
            _url(product_id),
            json={"variants": [_item("SKU-RED", "color", "red")]},
        )

        assert response.status_code == 200
        variants = await _active_variants(db_session, product_id)
        assert len(variants) == 1
        assert variants[0].id != red_id


class TestUpdateVariantsBusinessRules:
    async def test_duplicate_sku_in_payload(
        self, client: AsyncClient, db_session: AsyncSession, product: Product
    ) -> None:
        response = await client.patch(
            _url(product.id),
            json={
                "variants": [
                    _item("SKU-X", "color", "red"),
                    _item("sku-x", "color", "blue"),
                ]
            },
        )

        assert response.status_code == 422
        assert _error_code(response) == "PRODUCT_DUPLICATE_VARIANT_SKU"
        assert await _active_variants(db_session, product.id) == []

    async def test_duplicate_type_value_in_payload(
        self, client: AsyncClient, product: Product
    ) -> None:
        response = await client.patch(
            _url(product.id),
            json={
                "variants": [
                    _item("SKU-1", "color", "Red"),
                    _item("SKU-2", "color", "red"),
                ]
            },
        )

        assert response.status_code == 422
        assert _error_code(response) == "PRODUCT_DUPLICATE_VARIANT_OPTION"

    async def test_duplicate_variant_id_in_payload(
        self,
        client: AsyncClient,
        product: Product,
        red_variant: ProductVariant,
    ) -> None:
        response = await client.patch(
            _url(product.id),
            json={
                "variants": [
                    {**_item("SKU-1", "color", "red"), "id": str(red_variant.id)},
                    {**_item("SKU-2", "color", "blue"), "id": str(red_variant.id)},
                ]
            },
        )

        assert response.status_code == 422
        assert _error_code(response) == "PRODUCT_DUPLICATE_VARIANT_ID"

    async def test_unknown_variant_id(
        self, client: AsyncClient, product: Product
    ) -> None:
        response = await client.patch(
            _url(product.id),
            json={"variants": [{**_item("SKU-1"), "id": str(uuid.uuid4())}]},
        )

        assert response.status_code == 422
        assert _error_code(response) == "PRODUCT_VARIANT_NOT_FOUND"

    async def test_variant_id_of_another_product(
        self,
        client: AsyncClient,
        product: Product,
        foreign_variant: ProductVariant,
    ) -> None:
        response = await client.patch(
            _url(product.id),
            json={"variants": [{**_item("SKU-1"), "id": str(foreign_variant.id)}]},
        )

        assert response.status_code == 422
        assert _error_code(response) == "PRODUCT_VARIANT_NOT_FOUND"

    async def test_soft_deleted_variant_id_is_not_found(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
        red_variant: ProductVariant,
    ) -> None:
        red_variant.deleted_at = datetime.now(UTC)
        await db_session.commit()

        response = await client.patch(
            _url(product.id),
            json={"variants": [{**_item("SKU-RED"), "id": str(red_variant.id)}]},
        )

        assert response.status_code == 422
        assert _error_code(response) == "PRODUCT_VARIANT_NOT_FOUND"

    async def test_sku_used_by_another_product(
        self,
        client: AsyncClient,
        product: Product,
        foreign_variant: ProductVariant,
    ) -> None:
        response = await client.patch(
            _url(product.id),
            json={"variants": [_item("sku-foreign")]},
        )

        assert response.status_code == 409
        assert _error_code(response) == "PRODUCT_VARIANT_SKU_ALREADY_EXISTS"

    async def test_failed_request_changes_nothing(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
        red_variant: ProductVariant,
        foreign_variant: ProductVariant,
    ) -> None:
        product_id = product.id

        response = await client.patch(
            _url(product_id),
            json={
                "name": "Should Not Persist",
                "variants": [_item("SKU-FOREIGN", "color", "red")],
            },
        )

        assert response.status_code == 409
        db_session.expire_all()
        stored = (
            await db_session.execute(select(Product).where(Product.id == product_id))
        ).scalar_one()
        assert stored.name == "Edit Me"
        variants = await _active_variants(db_session, product_id)
        assert [v.sku for v in variants] == ["SKU-RED"]


class TestUpdateVariantsRequestValidation:
    async def test_null_variants_is_rejected(
        self, client: AsyncClient, product: Product
    ) -> None:
        response = await client.patch(_url(product.id), json={"variants": None})

        assert response.status_code == 422

    async def test_too_many_variants(
        self, client: AsyncClient, product: Product
    ) -> None:
        variants = [_item(f"SKU-{i}", "size", str(i)) for i in range(201)]

        response = await client.patch(_url(product.id), json={"variants": variants})

        assert response.status_code == 422

    @pytest.mark.parametrize(
        "override",
        [
            {"sku": ""},
            {"variant_type": "Color Type"},
            {"additional_price": "-1.00"},
            {"additional_price": "5.00"},
            {"currency": "usd"},
            {"id": "not-a-uuid"},
            {"unexpected": "x"},
        ],
    )
    async def test_invalid_variant_item(
        self, client: AsyncClient, product: Product, override: dict[str, Any]
    ) -> None:
        response = await client.patch(
            _url(product.id),
            json={"variants": [{**_item("SKU-OK"), **override}]},
        )

        assert response.status_code == 422
