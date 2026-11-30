import uuid
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.catalog.models.product import Product
from app.modules.catalog.models.product_media import ProductMedia
from app.modules.media.models.media_asset import MediaAsset

from .conftest import PRODUCTS_URL

pytestmark = pytest.mark.asyncio


def _url(product_id: uuid.UUID) -> str:
    return f"{PRODUCTS_URL}/{product_id}"


def _error_code(response) -> str:
    return response.json()["error"]["code"]


def _item(asset_id: uuid.UUID, role: str = "gallery", **extra: Any) -> dict[str, Any]:
    return {"media_asset_id": str(asset_id), "media_role": role, **extra}


async def _media(db_session: AsyncSession, product_id: uuid.UUID) -> list[ProductMedia]:
    db_session.expire_all()
    result = await db_session.execute(
        select(ProductMedia).where(ProductMedia.product_id == product_id)
    )
    return list(result.scalars().all())


class TestUpdateMediaSuccess:
    async def test_omitted_media_is_untouched(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
        primary_media: ProductMedia,
    ) -> None:
        product_id = product.id

        response = await client.patch(_url(product_id), json={"name": "Renamed"})

        assert response.status_code == 200
        assert len(await _media(db_session, product_id)) == 1

    async def test_creates_media(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
        ready_media_asset: MediaAsset,
        second_media_asset: MediaAsset,
    ) -> None:
        product_id = product.id
        a, b = ready_media_asset.id, second_media_asset.id

        response = await client.patch(
            _url(product_id),
            json={"media": [_item(a, "primary"), _item(b, "gallery", display_order=1)]},
        )

        assert response.status_code == 200
        assert len(await _media(db_session, product_id)) == 2

    async def test_updates_existing_media_by_id(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
        gallery_media: ProductMedia,
    ) -> None:
        product_id, media_id = product.id, gallery_media.id
        asset_id = gallery_media.media_asset_id

        response = await client.patch(
            _url(product_id),
            json={
                "media": [
                    {**_item(asset_id, "gallery", display_order=5), "id": str(media_id)}
                ]
            },
        )

        assert response.status_code == 200
        items = await _media(db_session, product_id)
        assert items[0].id == media_id
        assert items[0].display_order == 5

    async def test_missing_media_is_hard_deleted(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
        primary_media: ProductMedia,
        gallery_media: ProductMedia,
    ) -> None:
        product_id = product.id
        keep_id, keep_asset = primary_media.id, primary_media.media_asset_id

        response = await client.patch(
            _url(product_id),
            json={"media": [{**_item(keep_asset, "primary"), "id": str(keep_id)}]},
        )

        assert response.status_code == 200
        assert [m.id for m in await _media(db_session, product_id)] == [keep_id]

    async def test_empty_list_removes_all_media(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
        primary_media: ProductMedia,
        gallery_media: ProductMedia,
    ) -> None:
        product_id = product.id

        response = await client.patch(_url(product_id), json={"media": []})

        assert response.status_code == 200
        assert await _media(db_session, product_id) == []

    async def test_swaps_primary_between_existing_media(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
        primary_media: ProductMedia,
        gallery_media: ProductMedia,
    ) -> None:
        product_id = product.id
        p_id, p_asset = primary_media.id, primary_media.media_asset_id
        g_id, g_asset = gallery_media.id, gallery_media.media_asset_id

        response = await client.patch(
            _url(product_id),
            json={
                "media": [
                    {**_item(p_asset, "gallery"), "id": str(p_id)},
                    {**_item(g_asset, "primary"), "id": str(g_id)},
                ]
            },
        )

        assert response.status_code == 200
        by_id = {m.id: m for m in await _media(db_session, product_id)}
        assert by_id[p_id].media_role.value == "gallery"
        assert by_id[g_id].media_role.value == "primary"

    async def test_replaces_primary_with_new_asset(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
        primary_media: ProductMedia,
        second_media_asset: MediaAsset,
    ) -> None:
        product_id, old_id = product.id, primary_media.id
        new_asset = second_media_asset.id

        response = await client.patch(
            _url(product_id),
            json={"media": [_item(new_asset, "primary")]},
        )

        assert response.status_code == 200
        items = await _media(db_session, product_id)
        assert len(items) == 1
        assert items[0].id != old_id
        assert items[0].media_asset_id == new_asset


class TestUpdateMediaBusinessRules:
    async def test_duplicate_media_id(
        self,
        client: AsyncClient,
        product: Product,
        gallery_media: ProductMedia,
        ready_media_asset: MediaAsset,
    ) -> None:
        media_id, asset_id = gallery_media.id, gallery_media.media_asset_id
        other_asset = ready_media_asset.id

        response = await client.patch(
            _url(product.id),
            json={
                "media": [
                    {**_item(asset_id), "id": str(media_id)},
                    {**_item(other_asset), "id": str(media_id)},
                ]
            },
        )

        assert response.status_code == 422
        assert _error_code(response) == "PRODUCT_DUPLICATE_MEDIA_ID"

    async def test_unknown_media_id(
        self,
        client: AsyncClient,
        product: Product,
        ready_media_asset: MediaAsset,
    ) -> None:
        asset_id = ready_media_asset.id

        response = await client.patch(
            _url(product.id),
            json={"media": [{**_item(asset_id), "id": str(uuid.uuid4())}]},
        )

        assert response.status_code == 422
        assert _error_code(response) == "PRODUCT_MEDIA_NOT_FOUND"

    async def test_media_id_of_another_product(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
        other_product: Product,
        ready_media_asset: MediaAsset,
    ) -> None:
        from .conftest import _make_media

        foreign = await _make_media(
            db_session, other_product.id, ready_media_asset.id, "gallery"
        )
        foreign_id, asset_id = foreign.id, ready_media_asset.id

        response = await client.patch(
            _url(product.id),
            json={"media": [{**_item(asset_id), "id": str(foreign_id)}]},
        )

        assert response.status_code == 422
        assert _error_code(response) == "PRODUCT_MEDIA_NOT_FOUND"

    async def test_cannot_change_asset_of_existing_media(
        self,
        client: AsyncClient,
        product: Product,
        gallery_media: ProductMedia,
        ready_media_asset: MediaAsset,
    ) -> None:
        media_id, other_asset = gallery_media.id, ready_media_asset.id

        response = await client.patch(
            _url(product.id),
            json={"media": [{**_item(other_asset), "id": str(media_id)}]},
        )

        assert response.status_code == 422
        assert _error_code(response) == "PRODUCT_MEDIA_ASSET_IMMUTABLE"

    async def test_duplicate_asset_in_payload(
        self,
        client: AsyncClient,
        product: Product,
        ready_media_asset: MediaAsset,
    ) -> None:
        asset_id = ready_media_asset.id

        response = await client.patch(
            _url(product.id),
            json={"media": [_item(asset_id, "primary"), _item(asset_id, "gallery")]},
        )

        assert response.status_code == 422
        assert _error_code(response) == "PRODUCT_DUPLICATE_MEDIA_ASSET"

    async def test_multiple_primary(
        self,
        client: AsyncClient,
        product: Product,
        ready_media_asset: MediaAsset,
        second_media_asset: MediaAsset,
    ) -> None:
        a, b = ready_media_asset.id, second_media_asset.id

        response = await client.patch(
            _url(product.id),
            json={"media": [_item(a, "primary"), _item(b, "primary")]},
        )

        assert response.status_code == 422
        assert _error_code(response) == "PRODUCT_MULTIPLE_PRIMARY_MEDIA"

    async def test_new_asset_not_found(
        self, client: AsyncClient, product: Product
    ) -> None:
        response = await client.patch(
            _url(product.id), json={"media": [_item(uuid.uuid4())]}
        )

        assert response.status_code == 422
        assert _error_code(response) == "PRODUCT_MEDIA_ASSET_NOT_FOUND"

    async def test_new_asset_not_ready(
        self,
        client: AsyncClient,
        product: Product,
        pending_media_asset: MediaAsset,
    ) -> None:
        asset_id = pending_media_asset.id

        response = await client.patch(
            _url(product.id), json={"media": [_item(asset_id)]}
        )

        assert response.status_code == 409
        assert _error_code(response) == "PRODUCT_MEDIA_ASSET_NOT_READY"

    async def test_failed_request_changes_nothing(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
        primary_media: ProductMedia,
    ) -> None:
        product_id = product.id

        response = await client.patch(
            _url(product_id),
            json={"name": "Should Not Persist", "media": [_item(uuid.uuid4())]},
        )

        assert response.status_code == 422
        db_session.expire_all()
        stored = (
            await db_session.execute(select(Product).where(Product.id == product_id))
        ).scalar_one()
        assert stored.name == "Edit Me"
        assert len(await _media(db_session, product_id)) == 1


class TestUpdateMediaRequestValidation:
    async def test_null_media_is_rejected(
        self, client: AsyncClient, product: Product
    ) -> None:
        response = await client.patch(_url(product.id), json={"media": None})

        assert response.status_code == 422

    async def test_too_many_media(self, client: AsyncClient, product: Product) -> None:
        items = [_item(uuid.uuid4()) for _ in range(51)]

        response = await client.patch(_url(product.id), json={"media": items})

        assert response.status_code == 422

    @pytest.mark.parametrize(
        "override",
        [
            {"media_role": "not-a-role"},
            {"media_asset_id": "not-a-uuid"},
            {"display_order": -1},
            {"id": "not-a-uuid"},
            {"unexpected": 1},
        ],
    )
    async def test_invalid_item(
        self, client: AsyncClient, product: Product, override: dict[str, Any]
    ) -> None:
        item = {**_item(uuid.uuid4()), **override}

        response = await client.patch(_url(product.id), json={"media": [item]})

        assert response.status_code == 422
