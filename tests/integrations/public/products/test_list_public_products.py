import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

import pytest
from httpx import AsyncClient

from app.core.enums.record_status import RecordStatus
from app.modules.catalog.enums import ProductMediaRole
from app.modules.catalog.models.product_category import ProductCategory
from app.modules.media.enums import MediaFileRole, MediaStatus

from .conftest import PUBLIC_PRODUCTS_URL, ImageFactory, ProductFactory

pytestmark = pytest.mark.asyncio


async def _list(client: AsyncClient, **params: Any) -> dict[str, Any]:
    response = await client.get(PUBLIC_PRODUCTS_URL, params=params)

    assert response.status_code == 200, response.text
    return response.json()


def _ids(body: dict[str, Any]) -> set[str]:
    return {item["product_id"] for item in body["items"]}


class TestResponseShape:
    async def test_item_fields(
        self,
        client: AsyncClient,
        active_category: ProductCategory,
        make_product: ProductFactory,
    ) -> None:
        category_id = str(active_category.id)
        category_name = active_category.name
        category_slug = active_category.slug

        product = await make_product(
            active_category,
            name="Urban Backpack",
            short_description="Daily carry",
            is_featured=True,
            starting_price=Decimal("49.90"),
            currency="USD",
        )
        product_id, product_code, slug = str(product.id), product.product_code, product.slug

        response = await client.get(
            PUBLIC_PRODUCTS_URL, params={"category_id": category_id}
        )

        assert response.status_code == 200
        body = response.json()
        assert body["limit"] == 24
        assert body["has_next"] is False
        assert body["next_cursor"] is None
        assert len(body["items"]) == 1

        item = body["items"][0]
        assert item["product_id"] == product_id
        assert item["product_code"] == product_code
        assert item["name"] == "Urban Backpack"
        assert item["slug"] == slug
        assert item["short_description"] == "Daily carry"
        assert item["is_featured"] is True
        assert Decimal(str(item["starting_price"])) == Decimal("49.90")
        assert item["currency"] == "USD"
        assert item["primary_image"] is None
        assert item["category"] == {
            "category_id": category_id,
            "name": category_name,
            "slug": category_slug,
        }
        assert set(item) == {
            "product_id",
            "product_code",
            "name",
            "slug",
            "short_description",
            "category",
            "is_featured",
            "starting_price",
            "currency",
            "primary_image",
        }

    async def test_cache_header_is_public(
        self,
        client: AsyncClient,
        active_category: ProductCategory,
    ) -> None:
        response = await client.get(
            PUBLIC_PRODUCTS_URL, params={"category_id": str(active_category.id)}
        )

        assert response.status_code == 200
        assert response.headers["cache-control"] == "public, max-age=60"

    async def test_empty_result(
        self,
        client: AsyncClient,
        active_category: ProductCategory,
    ) -> None:
        body = await _list(client, category_id=str(active_category.id))

        assert body["items"] == []
        assert body["has_next"] is False
        assert body["next_cursor"] is None

    async def test_unknown_category_returns_empty_list(
        self, client: AsyncClient
    ) -> None:
        body = await _list(client, category_id=str(uuid.uuid4()))

        assert body["items"] == []


class TestVisibility:
    async def test_only_published_active_products_are_listed(
        self,
        client: AsyncClient,
        active_category: ProductCategory,
        make_product: ProductFactory,
    ) -> None:
        category_id = str(active_category.id)

        published = await make_product(active_category)
        draft = await make_product(active_category, status=RecordStatus.DRAFT)
        archived = await make_product(
            active_category,
            status=RecordStatus.ARCHIVED,
            published_at=datetime.now(UTC),
        )
        deleted = await make_product(
            active_category, deleted_at=datetime.now(UTC)
        )
        published_id = str(published.id)
        hidden_ids = {str(draft.id), str(archived.id), str(deleted.id)}

        body = await _list(client, category_id=category_id)

        assert _ids(body) == {published_id}
        assert _ids(body).isdisjoint(hidden_ids)

    async def test_status_query_param_cannot_reveal_drafts(
        self,
        client: AsyncClient,
        active_category: ProductCategory,
        make_product: ProductFactory,
    ) -> None:
        category_id = str(active_category.id)
        published = await make_product(active_category)
        await make_product(active_category, status=RecordStatus.DRAFT)
        published_id = str(published.id)

        body = await _list(client, category_id=category_id, status="draft")

        assert _ids(body) == {published_id}

    @pytest.mark.parametrize("include_subcategories", [True, False])
    async def test_products_in_inactive_category_are_hidden(
        self,
        client: AsyncClient,
        inactive_category: ProductCategory,
        make_product: ProductFactory,
        include_subcategories: bool,
    ) -> None:
        category_id = str(inactive_category.id)
        await make_product(inactive_category)

        body = await _list(
            client,
            category_id=category_id,
            include_subcategories=include_subcategories,
        )

        assert body["items"] == []

    async def test_inactive_category_products_are_hidden_without_category_filter(
        self,
        client: AsyncClient,
        inactive_category: ProductCategory,
        make_product: ProductFactory,
    ) -> None:
        product = await make_product(inactive_category, name="Zzz Hidden Item")
        product_id = str(product.id)

        body = await _list(client, q="Zzz Hidden Item")

        assert product_id not in _ids(body)


class TestPrimaryImage:
    async def test_ready_primary_image_url_is_returned(
        self,
        client: AsyncClient,
        active_category: ProductCategory,
        make_product: ProductFactory,
        attach_primary_image: ImageFactory,
    ) -> None:
        category_id = str(active_category.id)
        product = await make_product(active_category)
        url = await attach_primary_image(product)

        body = await _list(client, category_id=category_id)

        assert body["items"][0]["primary_image"] == {"url": url}

    async def test_unready_asset_gives_no_image_but_product_is_listed(
        self,
        client: AsyncClient,
        active_category: ProductCategory,
        make_product: ProductFactory,
        attach_primary_image: ImageFactory,
    ) -> None:
        category_id = str(active_category.id)
        product = await make_product(active_category)
        product_id = str(product.id)
        await attach_primary_image(product, asset_status=MediaStatus.PENDING)

        body = await _list(client, category_id=category_id)

        assert _ids(body) == {product_id}
        assert body["items"][0]["primary_image"] is None

    async def test_non_original_file_gives_no_image(
        self,
        client: AsyncClient,
        active_category: ProductCategory,
        make_product: ProductFactory,
        attach_primary_image: ImageFactory,
    ) -> None:
        category_id = str(active_category.id)
        other_role = next(
            role for role in MediaFileRole if role != MediaFileRole.ORIGINAL
        )
        product = await make_product(active_category)
        await attach_primary_image(product, file_role=other_role)

        body = await _list(client, category_id=category_id)

        assert body["items"][0]["primary_image"] is None

    async def test_storage_location_not_ready_gives_no_image(
        self,
        client: AsyncClient,
        active_category: ProductCategory,
        make_product: ProductFactory,
        attach_primary_image: ImageFactory,
    ) -> None:
        category_id = str(active_category.id)
        product = await make_product(active_category)
        await attach_primary_image(product, location_ready=False)

        body = await _list(client, category_id=category_id)

        assert body["items"][0]["primary_image"] is None

    async def test_gallery_media_is_not_used_as_primary_image(
        self,
        client: AsyncClient,
        active_category: ProductCategory,
        make_product: ProductFactory,
        attach_primary_image: ImageFactory,
    ) -> None:
        category_id = str(active_category.id)
        product = await make_product(active_category)
        await attach_primary_image(product, media_role=ProductMediaRole.GALLERY)

        body = await _list(client, category_id=category_id)

        assert body["items"][0]["primary_image"] is None


class TestSearch:
    async def test_matches_name_case_insensitively(
        self,
        client: AsyncClient,
        active_category: ProductCategory,
        make_product: ProductFactory,
    ) -> None:
        category_id = str(active_category.id)
        match = await make_product(active_category, name="Trail Duffel")
        await make_product(active_category, name="City Tote")
        match_id = str(match.id)

        body = await _list(client, category_id=category_id, q="TRAIL duff")

        assert _ids(body) == {match_id}

    async def test_matches_short_description(
        self,
        client: AsyncClient,
        active_category: ProductCategory,
        make_product: ProductFactory,
    ) -> None:
        category_id = str(active_category.id)
        match = await make_product(
            active_category,
            name="Plain Bag",
            short_description="Waterproof roll-top closure",
        )
        await make_product(active_category, name="Other Bag")
        match_id = str(match.id)

        body = await _list(client, category_id=category_id, q="waterproof")

        assert _ids(body) == {match_id}

    async def test_percent_is_matched_literally(
        self,
        client: AsyncClient,
        active_category: ProductCategory,
        make_product: ProductFactory,
    ) -> None:
        category_id = str(active_category.id)
        match = await make_product(active_category, name="100% Cotton Tote")
        await make_product(active_category, name="100 Cotton Tote")
        match_id = str(match.id)

        body = await _list(client, category_id=category_id, q="100%")

        assert _ids(body) == {match_id}

    async def test_underscore_is_matched_literally(
        self,
        client: AsyncClient,
        active_category: ProductCategory,
        make_product: ProductFactory,
    ) -> None:
        category_id = str(active_category.id)
        match = await make_product(active_category, name="A_B Weekender")
        await make_product(active_category, name="AxB Weekender")
        match_id = str(match.id)

        body = await _list(client, category_id=category_id, q="A_B")

        assert _ids(body) == {match_id}

    async def test_no_match_returns_empty_list(
        self,
        client: AsyncClient,
        active_category: ProductCategory,
        make_product: ProductFactory,
    ) -> None:
        category_id = str(active_category.id)
        await make_product(active_category, name="Trail Duffel")

        body = await _list(client, category_id=category_id, q="nonexistent")

        assert body["items"] == []

    @pytest.mark.parametrize("term", ["a", "x" * 101, "a\x00b"])
    async def test_invalid_search_term_is_rejected(
        self, client: AsyncClient, term: str
    ) -> None:
        response = await client.get(PUBLIC_PRODUCTS_URL, params={"q": term})

        assert response.status_code == 422


class TestCategoryFilter:
    async def test_parent_includes_subcategory_products_by_default(
        self,
        client: AsyncClient,
        active_category: ProductCategory,
        child_category: ProductCategory,
        other_category: ProductCategory,
        make_product: ProductFactory,
    ) -> None:
        category_id = str(active_category.id)
        parent_product = await make_product(active_category)
        child_product = await make_product(child_category)
        other_product = await make_product(other_category)
        expected = {str(parent_product.id), str(child_product.id)}
        excluded = str(other_product.id)

        body = await _list(client, category_id=category_id)

        assert _ids(body) == expected
        assert excluded not in _ids(body)

    async def test_exact_category_when_subcategories_disabled(
        self,
        client: AsyncClient,
        active_category: ProductCategory,
        child_category: ProductCategory,
        make_product: ProductFactory,
    ) -> None:
        category_id = str(active_category.id)
        parent_product = await make_product(active_category)
        await make_product(child_category)
        parent_id = str(parent_product.id)

        body = await _list(
            client, category_id=category_id, include_subcategories="false"
        )

        assert _ids(body) == {parent_id}

    async def test_child_category_filter_does_not_include_parent_products(
        self,
        client: AsyncClient,
        active_category: ProductCategory,
        child_category: ProductCategory,
        make_product: ProductFactory,
    ) -> None:
        child_id = str(child_category.id)
        await make_product(active_category)
        child_product = await make_product(child_category)
        child_product_id = str(child_product.id)

        body = await _list(client, category_id=child_id)

        assert _ids(body) == {child_product_id}

    async def test_inactive_subcategory_products_are_excluded(
        self,
        client: AsyncClient,
        active_category: ProductCategory,
        inactive_child_category: ProductCategory,
        make_product: ProductFactory,
    ) -> None:
        category_id = str(active_category.id)
        visible = await make_product(active_category)
        await make_product(inactive_child_category)
        visible_id = str(visible.id)

        body = await _list(client, category_id=category_id)

        assert _ids(body) == {visible_id}


class TestFeaturedFilter:
    @pytest.mark.parametrize(
        ("flag", "expect_featured"),
        [("true", True), ("false", False)],
    )
    async def test_is_featured_filter(
        self,
        client: AsyncClient,
        active_category: ProductCategory,
        make_product: ProductFactory,
        flag: str,
        expect_featured: bool,
    ) -> None:
        category_id = str(active_category.id)
        featured = await make_product(active_category, is_featured=True)
        regular = await make_product(active_category, is_featured=False)
        expected = {str(featured.id) if expect_featured else str(regular.id)}

        body = await _list(client, category_id=category_id, is_featured=flag)

        assert _ids(body) == expected