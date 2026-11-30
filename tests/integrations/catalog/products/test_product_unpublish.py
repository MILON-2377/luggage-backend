
import uuid
from datetime import UTC, datetime

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums.record_status import RecordStatus
from app.modules.catalog.models.product import Product

from .conftest import PRODUCTS_URL

pytestmark = pytest.mark.asyncio


def _unpublish_url() -> str:
    return f"{PRODUCTS_URL}/unpublish"


def _item(response) -> dict:
    return response.json()["items"][0]


def _error_code(response) -> str:
    return _item(response)["error_code"]


class TestUnpublishProduct:
    async def test_unpublishes_product_successfully(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
        admin,
    ) -> None:
        product.status = RecordStatus.PUBLISHED
        product.published_at = datetime.now(UTC)
        await db_session.commit()

        response = await client.post(
            _unpublish_url(),
            json={"product_ids": [str(product.id)]},
        )

        assert response.status_code == 200

        item = _item(response)
        assert item["product_id"] == str(product.id)
        assert item["success"] is True
        assert item["status"] == "draft"
        assert item["error_code"] is None
        assert item["error_message"] is None

        await db_session.refresh(product)

        assert product.status == RecordStatus.DRAFT
        assert product.published_at is None
        assert product.updated_by == admin.id

    async def test_product_not_found(
        self,
        client: AsyncClient,
    ) -> None:
        product_id = uuid.uuid4()

        response = await client.post(
            _unpublish_url(),
            json={"product_ids": [str(product_id)]},
        )

        assert response.status_code == 200

        item = _item(response)
        assert item["product_id"] == str(product_id)
        assert item["success"] is False
        assert item["status"] is None
        assert _error_code(response) == "PRODUCT_NOT_FOUND"

    async def test_rejects_draft_product(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
    ) -> None:
        product.status = RecordStatus.DRAFT
        product.published_at = None
        await db_session.commit()

        response = await client.post(
            _unpublish_url(),
            json={"product_ids": [str(product.id)]},
        )

        assert response.status_code == 200

        item = _item(response)
        assert item["product_id"] == str(product.id)
        assert item["success"] is False
        assert _error_code(response) == "PRODUCT_INVALID_STATUS_TRANSITION"

        await db_session.refresh(product)
        assert product.status == RecordStatus.DRAFT

    async def test_rejects_archived_product(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
    ) -> None:
        product.status = RecordStatus.ARCHIVED
        product.published_at = None
        await db_session.commit()

        response = await client.post(
            _unpublish_url(),
            json={"product_ids": [str(product.id)]},
        )

        assert response.status_code == 200

        item = _item(response)
        assert item["product_id"] == str(product.id)
        assert item["success"] is False
        assert _error_code(response) == "PRODUCT_INVALID_STATUS_TRANSITION"

        await db_session.refresh(product)
        assert product.status == RecordStatus.ARCHIVED

    async def test_rejects_already_unpublished_product(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
    ) -> None:
        product.status = RecordStatus.DRAFT
        product.published_at = None
        await db_session.commit()

        response = await client.post(
            _unpublish_url(),
            json={"product_ids": [str(product.id)]},
        )

        assert response.status_code == 200

        item = _item(response)
        assert item["product_id"] == str(product.id)
        assert item["success"] is False
        assert _error_code(response) == "PRODUCT_INVALID_STATUS_TRANSITION"

        await db_session.refresh(product)
        assert product.status == RecordStatus.DRAFT
