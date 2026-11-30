
import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums.record_status import RecordStatus
from app.modules.catalog.enums import ProductCategoryStatus, ProductMediaRole
from app.modules.catalog.models.product import Product
from app.modules.catalog.models.product_attribute import ProductAttribute
from app.modules.catalog.models.product_attribute_value import ProductAttributeValue
from app.modules.catalog.models.product_attribute_value_option import (
    ProductAttributeValueOption,
)
from app.modules.catalog.models.product_category import ProductCategory
from app.modules.catalog.models.product_media import ProductMedia
from app.modules.media.models.media_asset import MediaAsset

from .conftest import PRODUCTS_URL

pytestmark = pytest.mark.asyncio


def _publish_url() -> str:
    return f"{PRODUCTS_URL}/publish"


def _error_code(response) -> str:
    return response.json()["items"][0]["error_code"]


def _item(response) -> dict:
    return response.json()["items"][0]


class TestPublishProduct:
    async def test_publishes_product_successfully(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
        category: ProductCategory,
        primary_media: ProductMedia,
        admin,
    ) -> None:
        category.status = ProductCategoryStatus.ACTIVE
        await db_session.commit()

        response = await client.post(
            _publish_url(),
            json={"product_ids": [str(product.id)]},
        )

        assert response.status_code == 200

        item = _item(response)
        assert item["product_id"] == str(product.id)
        assert item["success"] is True
        assert item["status"] == "published"
        assert item["error_code"] is None
        assert item["error_message"] is None

        await db_session.refresh(product)

        assert product.status == RecordStatus.PUBLISHED
        assert product.published_at is not None
        assert product.updated_by == admin.id

    async def test_product_not_found(
        self,
        client: AsyncClient,
    ) -> None:
        product_id = uuid.uuid4()

        response = await client.post(
            _publish_url(),
            json={"product_ids": [str(product_id)]},
        )

        assert response.status_code == 200

        item = _item(response)
        assert item["product_id"] == str(product_id)
        assert item["success"] is False
        assert item["status"] is None
        assert _error_code(response) == "PRODUCT_NOT_FOUND"

    async def test_rejects_archived_product(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
        category: ProductCategory,
        primary_media: ProductMedia,
    ) -> None:
        category.status = ProductCategoryStatus.ACTIVE
        product.status = RecordStatus.ARCHIVED
        await db_session.commit()

        response = await client.post(
            _publish_url(),
            json={"product_ids": [str(product.id)]},
        )

        assert response.status_code == 200
        assert _item(response)["success"] is False
        assert _error_code(response) == "PRODUCT_INVALID_STATUS_TRANSITION"

        await db_session.refresh(product)
        assert product.status == RecordStatus.ARCHIVED

    async def test_rejects_inactive_category(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
        category: ProductCategory,
        primary_media: ProductMedia,
    ) -> None:
        category.status = ProductCategoryStatus.DRAFT
        await db_session.commit()

        response = await client.post(
            _publish_url(),
            json={"product_ids": [str(product.id)]},
        )

        assert response.status_code == 200
        assert _item(response)["success"] is False
        assert _error_code(response) == "PRODUCT_CATEGORY_NOT_ACTIVE"

    async def test_requires_primary_media(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
        category: ProductCategory,
    ) -> None:
        category.status = ProductCategoryStatus.ACTIVE
        await db_session.commit()

        response = await client.post(
            _publish_url(),
            json={"product_ids": [str(product.id)]},
        )

        assert response.status_code == 200
        assert _item(response)["success"] is False
        assert _error_code(response) == "PRODUCT_PRIMARY_MEDIA_REQUIRED"

    async def test_requires_ready_primary_media_asset(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
        category: ProductCategory,
        pending_media_asset: MediaAsset,
    ) -> None:
        category.status = ProductCategoryStatus.ACTIVE
        db_session.add(
            ProductMedia(
                id=uuid.uuid4(),
                product_id=product.id,
                media_asset_id=pending_media_asset.id,
                media_role=ProductMediaRole("primary"),
                display_order=0,
            )
        )
        await db_session.commit()

        response = await client.post(
            _publish_url(),
            json={"product_ids": [str(product.id)]},
        )

        assert response.status_code == 200
        assert _item(response)["success"] is False
        assert _error_code(response) == "PRODUCT_MEDIA_ASSET_NOT_READY"

    async def test_requires_required_category_attributes(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
        category: ProductCategory,
        primary_media: ProductMedia,
        required_attribute: ProductAttribute,
    ) -> None:
        category.status = ProductCategoryStatus.ACTIVE
        await db_session.commit()

        response = await client.post(
            _publish_url(),
            json={"product_ids": [str(product.id)]},
        )

        assert response.status_code == 200
        assert _item(response)["success"] is False
        assert _error_code(response) == "PRODUCT_MISSING_REQUIRED_ATTRIBUTE"

    async def test_rejects_already_published_product(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
        category: ProductCategory,
        primary_media: ProductMedia,
    ) -> None:
        from datetime import UTC, datetime

        category.status = ProductCategoryStatus.ACTIVE
        product.status = RecordStatus.PUBLISHED
        product.published_at = datetime.now(UTC)
        await db_session.commit()

        response = await client.post(
            _publish_url(),
            json={"product_ids": [str(product.id)]},
        )

        assert response.status_code == 200
        assert _item(response)["success"] is False
        assert _error_code(response) == "PRODUCT_INVALID_STATUS_TRANSITION"

    async def test_rejects_archived_category(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
        category: ProductCategory,
        primary_media: ProductMedia,
    ) -> None:
        category.status = ProductCategoryStatus.ARCHIVED
        await db_session.commit()

        response = await client.post(
            _publish_url(),
            json={"product_ids": [str(product.id)]},
        )

        assert response.status_code == 200
        assert _item(response)["success"] is False
        assert _error_code(response) == "PRODUCT_CATEGORY_NOT_ACTIVE"

    async def test_rejects_attribute_not_assigned_to_category(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
        category: ProductCategory,
        primary_media: ProductMedia,
        stray_attribute: ProductAttribute,
    ) -> None:
        db_session.add(
            ProductAttributeValue(
                id=uuid.uuid4(),
                product_id=product.id,
                attribute_id=stray_attribute.id,
                value="Test value",
                is_custom=False,
                display_order=0,
            )
        )
        await db_session.commit()

        response = await client.post(
            _publish_url(),
            json={"product_ids": [str(product.id)]},
        )

        assert response.status_code == 200
        assert _item(response)["success"] is False
        assert _error_code(response) == "PRODUCT_INVALID_CATEGORY_ATTRIBUTE"

    async def test_rejects_option_from_another_attribute(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        product: Product,
        category: ProductCategory,
        primary_media: ProductMedia,
        material_attribute: ProductAttribute,
        foreign_option,
    ) -> None:
        category.status = ProductCategoryStatus.ACTIVE

        value = ProductAttributeValue(
            id=uuid.uuid4(),
            product_id=product.id,
            attribute_id=material_attribute.id,
            value="Black",
            is_custom=False,
            display_order=0,
            selected_options=[
                ProductAttributeValueOption(
                    id=uuid.uuid4(),
                    option_id=foreign_option.id,
                )
            ],
        )
        db_session.add(value)
        await db_session.commit()

        response = await client.post(
            _publish_url(),
            json={"product_ids": [str(product.id)]},
        )

        assert response.status_code == 200
        assert _item(response)["success"] is False
        assert _error_code(response) == "PRODUCT_INVALID_ATTRIBUTE_OPTION"
