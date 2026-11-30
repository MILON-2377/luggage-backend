import base64
import json
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, NamedTuple

import pytest
import pytest_asyncio
from httpx import AsyncClient

from app.modules.catalog.models.product_category import ProductCategory

from .conftest import PUBLIC_PRODUCTS_URL, ProductFactory

pytestmark = pytest.mark.asyncio

SORTS = ["featured", "newest", "name", "price_asc", "price_desc"]
PRICE_SORTS = {"price_asc", "price_desc"}

T1 = datetime(2024, 1, 1, 10, 0, tzinfo=UTC)
T2 = datetime(2024, 2, 1, 10, 0, tzinfo=UTC)
T3 = datetime(2024, 3, 1, 10, 0, tzinfo=UTC)
T4 = datetime(2024, 4, 1, 10, 0, tzinfo=UTC)


class Row(NamedTuple):
    id: uuid.UUID
    name: str
    display_order: int
    price: Decimal | None
    published_at: datetime


@dataclass(frozen=True)
class Seeded:
    category_id: str
    rows: list[Row]


async def _list(client: AsyncClient, **params: Any) -> dict[str, Any]:
    response = await client.get(PUBLIC_PRODUCTS_URL, params=params)

    assert response.status_code == 200, response.text
    return response.json()


def _error_code(response) -> str:
    return response.json()["error"]["code"]


def _ids(body: dict[str, Any]) -> set[str]:
    return {item["product_id"] for item in body["items"]}


def _expected_ids(rows: list[Row], sort: str) -> list[str]:
    if sort == "featured":
        ordered = sorted(rows, key=lambda r: (r.display_order, r.id))
    elif sort == "newest":
        ordered = sorted(rows, key=lambda r: (r.published_at, r.id), reverse=True)
    elif sort == "name":
        ordered = sorted(rows, key=lambda r: (r.name.lower(), r.id))
    else:
        priced = [r for r in rows if r.price is not None]
        ordered = sorted(
            priced,
            key=lambda r: (r.price, r.id),
            reverse=sort == "price_desc",
        )

    return [str(r.id) for r in ordered]


def _params(seeded: Seeded, sort: str, **extra: Any) -> dict[str, Any]:
    params: dict[str, Any] = {
        "category_id": seeded.category_id,
        "sort": sort,
        **extra,
    }
    if sort in PRICE_SORTS:
        params["currency"] = "USD"
    return params


async def _collect_pages(
    client: AsyncClient,
    params: dict[str, Any],
    limit: int,
) -> list[dict[str, Any]]:
    pages: list[dict[str, Any]] = []
    cursor: str | None = None

    for _ in range(20):
        query = {**params, "limit": limit}
        if cursor is not None:
            query["cursor"] = cursor

        body = await _list(client, **query)
        pages.append(body)

        if not body["has_next"]:
            assert body["next_cursor"] is None
            return pages

        assert body["next_cursor"]
        assert len(body["items"]) == limit
        cursor = body["next_cursor"]

    raise AssertionError("Pagination did not terminate.")


def _tamper(cursor: str, **changes: Any) -> str:
    padded = cursor + "=" * (-len(cursor) % 4)
    data = json.loads(base64.urlsafe_b64decode(padded))
    data.update(changes)
    raw = json.dumps(data).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


@pytest_asyncio.fixture
async def seeded(
    active_category: ProductCategory,
    make_product: ProductFactory,
) -> Seeded:
    specs = [
        ("alpha", 0, Decimal("10.00"), T1),
        ("Bravo", 0, Decimal("10.00"), T1),
        ("bravo", 1, Decimal("20.00"), T2),
        ("charlie", 1, Decimal("20.00"), T2),
        ("Delta", 2, Decimal("30.00"), T3),
        ("echo", 3, None, T4),
    ]

    rows: list[Row] = []
    for name, display_order, price, published_at in specs:
        product = await make_product(
            active_category,
            name=name,
            display_order=display_order,
            starting_price=price,
            currency="USD" if price is not None else None,
            published_at=published_at,
        )
        rows.append(Row(product.id, name, display_order, price, published_at))

    return Seeded(category_id=str(active_category.id), rows=rows)


class TestPriceFilter:
    async def test_range_is_inclusive_and_scoped_to_currency(
        self,
        client: AsyncClient,
        active_category: ProductCategory,
        make_product: ProductFactory,
    ) -> None:
        category_id = str(active_category.id)
        usd_10 = await make_product(
            active_category, starting_price=Decimal("10.00"), currency="USD"
        )
        usd_20 = await make_product(
            active_category, starting_price=Decimal("20.00"), currency="USD"
        )
        usd_30 = await make_product(
            active_category, starting_price=Decimal("30.00"), currency="USD"
        )
        eur_20 = await make_product(
            active_category, starting_price=Decimal("20.00"), currency="EUR"
        )
        unpriced = await make_product(active_category)
        expected = {str(usd_20.id), str(usd_30.id)}
        excluded = {str(usd_10.id), str(eur_20.id), str(unpriced.id)}

        body = await _list(
            client,
            category_id=category_id,
            min_price="20",
            max_price="30",
            currency="USD",
        )

        assert _ids(body) == expected
        assert _ids(body).isdisjoint(excluded)

    async def test_min_price_only(
        self,
        client: AsyncClient,
        active_category: ProductCategory,
        make_product: ProductFactory,
    ) -> None:
        category_id = str(active_category.id)
        low = await make_product(
            active_category, starting_price=Decimal("10.00"), currency="USD"
        )
        high = await make_product(
            active_category, starting_price=Decimal("25.00"), currency="USD"
        )
        low_id, high_id = str(low.id), str(high.id)

        body = await _list(
            client, category_id=category_id, min_price="20", currency="USD"
        )

        assert _ids(body) == {high_id}
        assert low_id not in _ids(body)

    async def test_max_price_only(
        self,
        client: AsyncClient,
        active_category: ProductCategory,
        make_product: ProductFactory,
    ) -> None:
        category_id = str(active_category.id)
        low = await make_product(
            active_category, starting_price=Decimal("10.00"), currency="USD"
        )
        high = await make_product(
            active_category, starting_price=Decimal("25.00"), currency="USD"
        )
        low_id, high_id = str(low.id), str(high.id)

        body = await _list(
            client, category_id=category_id, max_price="20", currency="USD"
        )

        assert _ids(body) == {low_id}
        assert high_id not in _ids(body)

    async def test_currency_alone_filters_by_currency(
        self,
        client: AsyncClient,
        active_category: ProductCategory,
        make_product: ProductFactory,
    ) -> None:
        category_id = str(active_category.id)
        usd = await make_product(
            active_category, starting_price=Decimal("10.00"), currency="USD"
        )
        eur = await make_product(
            active_category, starting_price=Decimal("10.00"), currency="EUR"
        )
        usd_id, eur_id = str(usd.id), str(eur.id)

        body = await _list(client, category_id=category_id, currency="EUR")

        assert _ids(body) == {eur_id}
        assert usd_id not in _ids(body)

    @pytest.mark.parametrize(
        "extra",
        [
            {"min_price": "5"},
            {"max_price": "5"},
            {"sort": "price_asc"},
            {"sort": "price_desc"},
        ],
    )
    async def test_price_usage_requires_currency(
        self, client: AsyncClient, extra: dict[str, str]
    ) -> None:
        response = await client.get(PUBLIC_PRODUCTS_URL, params=extra)

        assert response.status_code == 422
        assert _error_code(response) == "PUBLIC_PRODUCT_PRICE_CURRENCY_REQUIRED"

    async def test_min_price_greater_than_max_price(
        self, client: AsyncClient
    ) -> None:
        response = await client.get(
            PUBLIC_PRODUCTS_URL,
            params={"min_price": "30", "max_price": "10", "currency": "USD"},
        )

        assert response.status_code == 422
        assert _error_code(response) == "PUBLIC_PRODUCT_INVALID_PRICE_RANGE"

    @pytest.mark.parametrize(
        "params",
        [
            {"min_price": "-1"},
            {"min_price": "1.234"},
            {"max_price": "abc"},
            {"currency": "usd"},
            {"currency": "US"},
            {"limit": "0"},
            {"limit": "49"},
            {"sort": "bogus"},
            {"category_id": "not-a-uuid"},
            {"cursor": "a" * 513},
        ],
    )
    async def test_invalid_query_params_are_rejected(
        self, client: AsyncClient, params: dict[str, str]
    ) -> None:
        response = await client.get(PUBLIC_PRODUCTS_URL, params=params)

        assert response.status_code == 422


class TestLimit:
    async def test_limit_is_respected_and_reports_next_page(
        self,
        client: AsyncClient,
        active_category: ProductCategory,
        make_product: ProductFactory,
    ) -> None:
        category_id = str(active_category.id)
        for _ in range(3):
            await make_product(active_category)

        body = await _list(client, category_id=category_id, limit=2)

        assert len(body["items"]) == 2
        assert body["limit"] == 2
        assert body["has_next"] is True
        assert body["next_cursor"]

    async def test_exact_limit_has_no_next_page(
        self,
        client: AsyncClient,
        active_category: ProductCategory,
        make_product: ProductFactory,
    ) -> None:
        category_id = str(active_category.id)
        for _ in range(2):
            await make_product(active_category)

        body = await _list(client, category_id=category_id, limit=2)

        assert len(body["items"]) == 2
        assert body["has_next"] is False
        assert body["next_cursor"] is None


class TestSortOrder:
    @pytest.mark.parametrize("sort", SORTS)
    async def test_order_matches_expected(
        self, client: AsyncClient, seeded: Seeded, sort: str
    ) -> None:
        body = await _list(client, **_params(seeded, sort), limit=48)

        actual = [item["product_id"] for item in body["items"]]
        assert actual == _expected_ids(seeded.rows, sort)

    @pytest.mark.parametrize("sort", sorted(PRICE_SORTS))
    async def test_price_sorts_exclude_unpriced_products(
        self, client: AsyncClient, seeded: Seeded, sort: str
    ) -> None:
        unpriced = {str(r.id) for r in seeded.rows if r.price is None}

        body = await _list(client, **_params(seeded, sort), limit=48)

        assert _ids(body).isdisjoint(unpriced)
        assert len(body["items"]) == len(seeded.rows) - len(unpriced)

    async def test_default_sort_is_featured(
        self, client: AsyncClient, seeded: Seeded
    ) -> None:
        body = await _list(client, category_id=seeded.category_id, limit=48)

        actual = [item["product_id"] for item in body["items"]]
        assert actual == _expected_ids(seeded.rows, "featured")


class TestCursorPaging:
    @pytest.mark.parametrize("limit", [1, 2])
    @pytest.mark.parametrize("sort", SORTS)
    async def test_paging_visits_every_item_once_in_order(
        self,
        client: AsyncClient,
        seeded: Seeded,
        sort: str,
        limit: int,
    ) -> None:
        expected = _expected_ids(seeded.rows, sort)

        pages = await _collect_pages(client, _params(seeded, sort), limit)

        paged = [item["product_id"] for page in pages for item in page["items"]]
        assert paged == expected
        assert len(set(paged)) == len(paged)
        assert len(pages) == -(-len(expected) // limit)

    async def test_limit_can_change_between_pages(
        self, client: AsyncClient, seeded: Seeded
    ) -> None:
        expected = _expected_ids(seeded.rows, "featured")
        params = _params(seeded, "featured")

        first = await _list(client, **params, limit=2)
        second = await _list(
            client, **params, limit=3, cursor=first["next_cursor"]
        )

        assert [i["product_id"] for i in second["items"]] == expected[2:5]


class TestInvalidCursor:
    @pytest.mark.parametrize(
        "cursor",
        ["not-a-cursor", "e30", "W10", "bnVsbA", "!!!!"],
    )
    async def test_garbage_cursor_is_rejected(
        self, client: AsyncClient, cursor: str
    ) -> None:
        response = await client.get(
            PUBLIC_PRODUCTS_URL, params={"cursor": cursor}
        )

        assert response.status_code == 400
        assert _error_code(response) == "INVALID_CURSOR"

    async def test_cursor_from_another_sort_is_rejected(
        self, client: AsyncClient, seeded: Seeded
    ) -> None:
        first = await _list(client, **_params(seeded, "featured"), limit=1)

        response = await client.get(
            PUBLIC_PRODUCTS_URL,
            params={
                **_params(seeded, "name"),
                "cursor": first["next_cursor"],
            },
        )

        assert response.status_code == 400
        assert _error_code(response) == "INVALID_CURSOR"

    async def test_cursor_from_other_price_direction_is_rejected(
        self, client: AsyncClient, seeded: Seeded
    ) -> None:
        first = await _list(client, **_params(seeded, "price_asc"), limit=1)

        response = await client.get(
            PUBLIC_PRODUCTS_URL,
            params={
                **_params(seeded, "price_desc"),
                "cursor": first["next_cursor"],
            },
        )

        assert response.status_code == 400
        assert _error_code(response) == "INVALID_CURSOR"

    @pytest.mark.parametrize(
        "changed",
        [
            {"is_featured": "false"},
            {"q": "alpha"},
            {"include_subcategories": "false"},
            {"category_id": str(uuid.uuid4())},
        ],
    )
    async def test_cursor_with_changed_filters_is_rejected(
        self,
        client: AsyncClient,
        seeded: Seeded,
        changed: dict[str, str],
    ) -> None:
        first = await _list(client, **_params(seeded, "featured"), limit=1)

        response = await client.get(
            PUBLIC_PRODUCTS_URL,
            params={
                **_params(seeded, "featured"),
                **changed,
                "cursor": first["next_cursor"],
            },
        )

        assert response.status_code == 400
        assert _error_code(response) == "INVALID_CURSOR"

    @pytest.mark.parametrize(
        ("sort", "changes"),
        [
            ("featured", {"k": 2**40}),
            ("featured", {"k": -1}),
            ("featured", {"k": "abc"}),
            ("featured", {"k": True}),
            ("featured", {"i": "not-a-uuid"}),
            ("featured", {"v": 2}),
            ("name", {"k": "a\u0000b"}),
            ("name", {"k": ""}),
            ("name", {"k": 5}),
            ("newest", {"k": "not-a-date"}),
            ("newest", {"k": "2020-01-01T00:00:00"}),
            ("newest", {"k": "9999-01-01T00:00:00+00:00"}),
            ("newest", {"k": 5}),
            ("price_asc", {"k": "1e400"}),
            ("price_asc", {"k": "-5"}),
            ("price_asc", {"k": "abc"}),
            ("price_asc", {"k": "10.123"}),
            ("price_asc", {"k": 10}),
        ],
    )
    async def test_tampered_cursor_is_rejected_not_a_server_error(
        self,
        client: AsyncClient,
        seeded: Seeded,
        sort: str,
        changes: dict[str, Any],
    ) -> None:
        first = await _list(client, **_params(seeded, sort), limit=1)
        forged = _tamper(first["next_cursor"], **changes)

        response = await client.get(
            PUBLIC_PRODUCTS_URL,
            params={**_params(seeded, sort), "cursor": forged},
        )

        assert response.status_code == 400
        assert _error_code(response) == "INVALID_CURSOR"