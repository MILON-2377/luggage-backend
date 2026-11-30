import uuid
from decimal import Decimal
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.catalog.models.product import Product

from .conftest import PRODUCTS_URL

pytestmark = pytest.mark.asyncio


def _url(product_id: uuid.UUID | str) -> str:
    return f"{PRODUCTS_URL}/{product_id}"


def _error_code(response) -> str:
    return response.json()["error"]["code"]


async def _reload(db_session: AsyncSession, product_id: uuid.UUID) -> Product:
    db_session.expire_all()
    result = await db_session.execute(select(Product).where(Product.id == product_id))
    return result.scalar_one()


class TestUpdateProductSuccess:
    async def test_updates_single_field_and_keeps_others(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
    ) -> None:
        response = await client.patch(_url(product.id), json={"name": "Renamed"})

        assert response.status_code == 200
        body = response.json()
        assert body["name"] == "Renamed"
        assert body["product_code"] == "PC-EDIT-001"
        assert body["slug"] == "edit-me"
        assert body["status"] == "draft"

        stored = await _reload(db_session, product.id)
        assert stored.name == "Renamed"
        assert stored.slug == "edit-me"
        assert stored.short_description == "Short"
        assert stored.starting_price == Decimal("10.00")
        assert stored.minimum_order_quantity == 5

    async def test_updates_all_fields(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
    ) -> None:
        payload = {
            "product_code": "PC-NEW-999",
            "name": "New Name",
            "short_description": "New short",
            "description": "New description",
            "starting_price": "99.90",
            "currency": "EUR",
            "minimum_order_quantity": 20,
            "is_featured": True,
            "display_order": 9,
        }

        response = await client.patch(_url(product.id), json=payload)

        assert response.status_code == 200
        body = response.json()
        assert body["product_code"] == "PC-NEW-999"
        assert body["short_description"] == "New short"
        assert Decimal(str(body["starting_price"])) == Decimal("99.90")
        assert body["currency"] == "EUR"
        assert body["minimum_order_quantity"] == 20
        assert body["is_featured"] is True
        assert body["display_order"] == 9

        stored = await _reload(db_session, product.id)
        assert stored.product_code == "PC-NEW-999"
        assert stored.currency == "EUR"
        assert stored.is_featured is True

    async def test_slug_is_unchanged_when_name_changes(
        self,
        client: AsyncClient,
        product: Product,
    ) -> None:
        response = await client.patch(
            _url(product.id), json={"name": "Totally Different"}
        )

        assert response.status_code == 200
        assert response.json()["slug"] == "edit-me"

    async def test_clears_nullable_text_fields(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
    ) -> None:
        response = await client.patch(
            _url(product.id),
            json={"short_description": None, "description": None},
        )

        assert response.status_code == 200
        stored = await _reload(db_session, product.id)
        assert stored.short_description is None
        assert stored.description is None
        assert stored.name == "Edit Me"

    async def test_clears_price_and_currency_together(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
    ) -> None:
        response = await client.patch(
            _url(product.id),
            json={"starting_price": None, "currency": None},
        )

        assert response.status_code == 200
        stored = await _reload(db_session, product.id)
        assert stored.starting_price is None
        assert stored.currency is None

    async def test_changes_price_only_keeps_stored_currency(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
    ) -> None:
        response = await client.patch(
            _url(product.id), json={"starting_price": "20.00"}
        )

        assert response.status_code == 200
        stored = await _reload(db_session, product.id)
        assert stored.starting_price == Decimal("20.00")
        assert stored.currency == "USD"

    async def test_changes_currency_only_keeps_stored_price(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
    ) -> None:
        response = await client.patch(_url(product.id), json={"currency": "GBP"})

        assert response.status_code == 200
        stored = await _reload(db_session, product.id)
        assert stored.currency == "GBP"
        assert stored.starting_price == Decimal("10.00")

    async def test_can_set_price_and_currency_on_product_without_them(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        other_product: Product,
    ) -> None:
        response = await client.patch(
            _url(other_product.id),
            json={"starting_price": "5.00", "currency": "USD"},
        )

        assert response.status_code == 200
        stored = await _reload(db_session, other_product.id)
        assert stored.starting_price == Decimal("5.00")
        assert stored.currency == "USD"

    async def test_keeping_own_product_code_is_allowed(
        self,
        client: AsyncClient,
        product: Product,
    ) -> None:
        response = await client.patch(
            _url(product.id),
            json={"product_code": "PC-EDIT-001", "name": "Same Code"},
        )

        assert response.status_code == 200

    async def test_own_product_code_in_different_case_is_allowed(
        self,
        client: AsyncClient,
        product: Product,
    ) -> None:
        response = await client.patch(
            _url(product.id),
            json={"product_code": "pc-edit-001"},
        )

        assert response.status_code == 200
        assert response.json()["product_code"] == "pc-edit-001"

    async def test_whitespace_is_stripped(
        self,
        client: AsyncClient,
        product: Product,
    ) -> None:
        response = await client.patch(
            _url(product.id),
            json={"name": "  Trimmed Name  ", "product_code": "  PC-TRIM-1  "},
        )

        assert response.status_code == 200
        assert response.json()["name"] == "Trimmed Name"
        assert response.json()["product_code"] == "PC-TRIM-1"

    async def test_same_values_are_accepted(
        self,
        client: AsyncClient,
        product: Product,
    ) -> None:
        response = await client.patch(_url(product.id), json={"name": "Edit Me"})

        assert response.status_code == 200
        assert response.json()["name"] == "Edit Me"

    async def test_other_products_are_not_modified(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
        other_product: Product,
    ) -> None:
        await client.patch(_url(product.id), json={"name": "Changed"})

        stored = await _reload(db_session, other_product.id)
        assert stored.name == "Other Product"


class TestUpdateProductBusinessRules:
    async def test_product_not_found(self, client: AsyncClient) -> None:
        response = await client.patch(_url(uuid.uuid4()), json={"name": "Ghost"})

        assert response.status_code == 404
        assert _error_code(response) == "PRODUCT_NOT_FOUND"

    async def test_soft_deleted_product_is_not_found(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
    ) -> None:
        from datetime import UTC, datetime

        product.deleted_at = datetime.now(UTC)
        await db_session.commit()

        response = await client.patch(_url(product.id), json={"name": "Nope"})

        assert response.status_code == 404

    async def test_product_code_taken_by_another_product(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
        other_product: Product,
    ) -> None:
        response = await client.patch(
            _url(product.id),
            json={"product_code": other_product.product_code},
        )

        assert response.status_code == 409
        assert _error_code(response) == "PRODUCT_CODE_ALREADY_EXISTS"

        stored = await _reload(db_session, product.id)
        assert stored.product_code == "PC-EDIT-001"

    async def test_product_code_conflict_is_case_insensitive(
        self,
        client: AsyncClient,
        product: Product,
        other_product: Product,
    ) -> None:
        response = await client.patch(
            _url(product.id),
            json={"product_code": other_product.product_code.lower()},
        )

        assert response.status_code == 409
        assert _error_code(response) == "PRODUCT_CODE_ALREADY_EXISTS"

    async def test_product_code_of_soft_deleted_product_can_be_reused(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
        other_product: Product,
    ) -> None:
        from datetime import UTC, datetime

        other_product.deleted_at = datetime.now(UTC)
        await db_session.commit()

        response = await client.patch(
            _url(product.id),
            json={"product_code": "PC-OTHER-002"},
        )

        assert response.status_code == 200

    async def test_clearing_price_but_not_currency_is_rejected(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
    ) -> None:
        response = await client.patch(_url(product.id), json={"starting_price": None})

        assert response.status_code == 422
        assert _error_code(response) == "PRODUCT_PRICE_CURRENCY_MISMATCH"

        stored = await _reload(db_session, product.id)
        assert stored.starting_price == Decimal("10.00")

    async def test_clearing_currency_but_not_price_is_rejected(
        self,
        client: AsyncClient,
        product: Product,
    ) -> None:
        response = await client.patch(_url(product.id), json={"currency": None})

        assert response.status_code == 422
        assert _error_code(response) == "PRODUCT_PRICE_CURRENCY_MISMATCH"

    async def test_setting_currency_on_product_without_price_is_rejected(
        self,
        client: AsyncClient,
        other_product: Product,
    ) -> None:
        response = await client.patch(_url(other_product.id), json={"currency": "USD"})

        assert response.status_code == 422
        assert _error_code(response) == "PRODUCT_PRICE_CURRENCY_MISMATCH"

    async def test_setting_price_on_product_without_currency_is_rejected(
        self,
        client: AsyncClient,
        other_product: Product,
    ) -> None:
        response = await client.patch(
            _url(other_product.id),
            json={"starting_price": "5.00"},
        )

        assert response.status_code == 422
        assert _error_code(response) == "PRODUCT_PRICE_CURRENCY_MISMATCH"

    async def test_failed_update_changes_nothing(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
        other_product: Product,
    ) -> None:
        response = await client.patch(
            _url(product.id),
            json={
                "name": "Should Not Persist",
                "product_code": other_product.product_code,
            },
        )

        assert response.status_code == 409
        stored = await _reload(db_session, product.id)
        assert stored.name == "Edit Me"


class TestUpdateProductRequestValidation:
    async def test_empty_body_is_rejected(
        self,
        client: AsyncClient,
        product: Product,
    ) -> None:
        response = await client.patch(_url(product.id), json={})

        assert response.status_code == 422

    async def test_invalid_product_id_in_path(self, client: AsyncClient) -> None:
        response = await client.patch(_url("not-a-uuid"), json={"name": "x"})

        assert response.status_code == 422

    @pytest.mark.parametrize(
        "field",
        [
            "product_code",
            "name",
            "minimum_order_quantity",
            "is_featured",
            "display_order",
        ],
    )
    async def test_null_is_rejected_for_required_fields(
        self,
        client: AsyncClient,
        product: Product,
        field: str,
    ) -> None:
        response = await client.patch(_url(product.id), json={field: None})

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
            ("is_featured", "maybe"),
        ],
    )
    async def test_invalid_field_values(
        self,
        client: AsyncClient,
        product: Product,
        field: str,
        value: Any,
    ) -> None:
        response = await client.patch(_url(product.id), json={field: value})

        assert response.status_code == 422

    @pytest.mark.parametrize(
        "field",
        [
            "slug",
            "status",
            "category_id",
            "unexpected",
        ],
    )
    async def test_unknown_or_unsupported_fields_are_rejected(
        self,
        client: AsyncClient,
        product: Product,
        field: str,
    ) -> None:
        response = await client.patch(_url(product.id), json={field: "value"})

        assert response.status_code == 422

    async def test_price_and_currency_sent_together_with_null_mismatch(
        self,
        client: AsyncClient,
        product: Product,
    ) -> None:
        response = await client.patch(
            _url(product.id),
            json={"starting_price": None, "currency": "USD"},
        )

        assert response.status_code == 422

    async def test_price_with_null_currency_sent_together(
        self,
        client: AsyncClient,
        product: Product,
    ) -> None:
        response = await client.patch(
            _url(product.id),
            json={"starting_price": "5.00", "currency": None},
        )

        assert response.status_code == 422
