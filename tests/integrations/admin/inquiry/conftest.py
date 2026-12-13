import uuid
from collections.abc import AsyncGenerator, Awaitable, Callable
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

import pytest
import pytest_asyncio
from asgi_lifespan import LifespanManager
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

import app.core.rate_limit.dependencies as rate_limit_dependencies
from app.core.contracts.storage.media import (
    AbstractMediaStorage,
    SignedUpload,
    VerifiedAsset,
)
from app.core.database.base import Base
from app.core.database.session import AsyncSessionLocal
from app.core.enums.record_status import RecordStatus
from app.core.storage.dependencies import get_media_storage
from app.main import app
from app.modules.authentication.dependencies.current_admin import get_current_admin
from app.modules.authentication.enums import AdminUserStatus
from app.modules.authentication.models import AdminUser
from app.modules.catalog.enums import ProductCategoryStatus
from app.modules.catalog.models.product import Product
from app.modules.catalog.models.product_category import ProductCategory
from app.modules.catalog.models.product_variant import ProductVariant
from app.modules.inquiry.models.inquiry import Inquiry
from app.modules.inquiry.models.inquiry_attachment import InquiryAttachment
from app.modules.inquiry.models.inquiry_item import InquiryItem
from app.modules.media.enums import MediaStatus, MediaType, StorageProvider
from app.modules.media.models.media_asset import MediaAsset

INQUIRIES_URL = "/api/v1/admin/inquiries"

InquiryFactory = Callable[..., Awaitable[Inquiry]]
ItemsFactory = Callable[[Inquiry, int], Awaitable[None]]
AttachmentsFactory = Callable[[Inquiry, int], Awaitable[None]]
AdminFactory = Callable[..., Awaitable[AdminUser]]


PUBLIC_INQUIRIES_URL = "/api/v1/public/inquiries"
PUBLIC_ATTACHMENTS_URL = f"{PUBLIC_INQUIRIES_URL}/attachments"

ProductFactory = Callable[..., Awaitable[Product]]
VariantFactory = Callable[..., Awaitable[ProductVariant]]
MediaAssetFactory = Callable[..., Awaitable[MediaAsset]]


async def _create_admin(
    db_session: AsyncSession,
    *,
    status: AdminUserStatus = AdminUserStatus.INVITED,
    deleted_at: datetime | None = None,
) -> AdminUser:
    instance = AdminUser(
        id=uuid.uuid4(),
        email=f"inquiry-admin-{uuid.uuid4().hex[:12]}@example.com",
        password_hash=(
            None if status == AdminUserStatus.INVITED else "not-a-real-hash"
        ),
        status=status,
        deleted_at=deleted_at,
    )
    db_session.add(instance)
    await db_session.commit()
    return instance


@pytest_asyncio.fixture
async def admin(db_session: AsyncSession) -> AdminUser:
    return await _create_admin(db_session)


@pytest_asyncio.fixture
async def make_admin(db_session: AsyncSession) -> AdminFactory:
    async def factory(**overrides: Any) -> AdminUser:
        return await _create_admin(db_session, **overrides)

    return factory


@pytest_asyncio.fixture
async def make_inquiry(db_session: AsyncSession) -> InquiryFactory:
    async def factory(**overrides: Any) -> Inquiry:
        suffix = uuid.uuid4().hex[:8]
        values: dict[str, Any] = {
            "id": uuid.uuid4(),
            "inquiry_number": f"INQ-{suffix.upper()}",
            "customer_name": f"Customer {suffix}",
            "email": f"customer-{suffix}@example.com",
            "message": "Please send a quote.",
        }
        values.update(overrides)

        instance = Inquiry(**values)
        db_session.add(instance)
        await db_session.commit()
        return instance

    return factory


@pytest_asyncio.fixture
async def add_items(db_session: AsyncSession) -> ItemsFactory:
    async def factory(inquiry: Inquiry, count: int) -> None:
        db_session.add_all(
            InquiryItem(
                id=uuid.uuid4(),
                inquiry_id=inquiry.id,
                product_name=f"Product {index}",
                quantity=1,
            )
            for index in range(count)
        )
        await db_session.commit()

    return factory


@pytest_asyncio.fixture
async def add_attachments(db_session: AsyncSession) -> AttachmentsFactory:
    async def factory(inquiry: Inquiry, count: int) -> None:
        for index in range(count):
            asset = MediaAsset(
                id=uuid.uuid4(),
                original_filename=f"file-{index}.pdf",
                media_type=next(iter(MediaType)),
                status=MediaStatus.READY,
            )
            db_session.add(asset)
            await db_session.flush()

            db_session.add(
                InquiryAttachment(
                    id=uuid.uuid4(),
                    inquiry_id=inquiry.id,
                    media_asset_id=asset.id,
                    file_name=f"file-{index}.pdf",
                )
            )
        await db_session.commit()

    return factory


@pytest_asyncio.fixture
async def client(admin: AdminUser):
    app.dependency_overrides[get_current_admin] = lambda: admin

    try:
        async with LifespanManager(
            app,
            startup_timeout=30,
            shutdown_timeout=30,
        ):
            async with AsyncClient(
                transport=ASGITransport(app=app),
                base_url="http://test",
            ) as test_client:
                yield test_client
    finally:
        app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def anonymous_client():
    async with LifespanManager(
        app,
        startup_timeout=30,
        shutdown_timeout=30,
    ):
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
        ) as test_client:
            yield test_client


def utc(year: int, month: int, day: int, hour: int = 0) -> datetime:
    return datetime(year, month, day, hour, tzinfo=UTC)


async def _truncate_all(session: AsyncSession) -> None:
    await session.rollback()
    tables = ", ".join(f'"{table.name}"' for table in Base.metadata.sorted_tables)
    await session.execute(text(f"TRUNCATE TABLE {tables} RESTART IDENTITY CASCADE"))
    await session.commit()


@pytest_asyncio.fixture
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        await _truncate_all(session)
        try:
            yield session
        finally:
            await _truncate_all(session)


class FakeRateLimitStorage:
    def __init__(self) -> None:
        self.allowed = True
        self.keys: list[str] = []

    async def consume(
        self,
        *,
        key: str,
        capacity: int,
        refill_rate: float,
        cost: float,
    ) -> SimpleNamespace:
        self.keys.append(key)
        return SimpleNamespace(
            allowed=self.allowed,
            limit=capacity,
            remaining_tokens=float(capacity - 1) if self.allowed else 0.0,
            reset_after=60.0,
            retry_after=0.0 if self.allowed else 30.0,
        )


@pytest.fixture
def rate_limit_storage(monkeypatch: pytest.MonkeyPatch) -> FakeRateLimitStorage:
    storage = FakeRateLimitStorage()
    monkeypatch.setattr(rate_limit_dependencies, "_storage", storage)
    return storage


@pytest_asyncio.fixture
async def category(db_session: AsyncSession) -> ProductCategory:
    instance = ProductCategory(
        id=uuid.uuid4(),
        name="Travel Bags",
        slug="travel-bags",
        status=ProductCategoryStatus.ACTIVE,
    )
    db_session.add(instance)
    await db_session.commit()
    return instance


@pytest_asyncio.fixture
async def make_product(
    db_session: AsyncSession,
    category: ProductCategory,
) -> ProductFactory:
    async def factory(**overrides: Any) -> Product:
        suffix = uuid.uuid4().hex[:8]
        values: dict[str, Any] = {
            "id": uuid.uuid4(),
            "category_id": category.id,
            "product_code": f"PC-{suffix.upper()}",
            "name": f"Product {suffix}",
            "slug": f"product-{suffix}",
            "minimum_order_quantity": 1,
            "status": RecordStatus.PUBLISHED,
            "published_at": datetime.now(UTC),
        }
        values.update(overrides)

        instance = Product(**values)
        db_session.add(instance)
        await db_session.commit()
        return instance

    return factory


@pytest_asyncio.fixture
async def make_variant(db_session: AsyncSession) -> VariantFactory:
    async def factory(product: Product, **overrides: Any) -> ProductVariant:
        suffix = uuid.uuid4().hex[:8]
        values: dict[str, Any] = {
            "id": uuid.uuid4(),
            "product_id": product.id,
            "sku": f"SKU-{suffix.upper()}",
            "name": f"Variant {suffix}",
            "variant_type": "color",
            "variant_value": f"value-{suffix}",
        }
        values.update(overrides)

        instance = ProductVariant(**values)
        db_session.add(instance)
        await db_session.commit()
        return instance

    return factory


@pytest_asyncio.fixture
async def make_media_asset(db_session: AsyncSession) -> MediaAssetFactory:
    async def factory(
        status: MediaStatus = MediaStatus.READY,
        original_filename: str = "spec-sheet.pdf",
    ) -> MediaAsset:
        instance = MediaAsset(
            id=uuid.uuid4(),
            original_filename=original_filename,
            media_type=next(iter(MediaType)),
            status=status,
        )
        db_session.add(instance)
        await db_session.commit()
        return instance

    return factory


class FakeMediaStorage(AbstractMediaStorage):
    def __init__(self) -> None:
        self.signed_uploads: list[dict[str, Any]] = []
        self.verified: list[str] = []
        self.deleted: list[str] = []
        self.create_error: Exception | None = None
        self.verify_error: Exception | None = None
        self.verified_file_size: int | None = 2048

    @property
    def provider(self) -> StorageProvider:
        return next(iter(StorageProvider))

    async def create_signed_upload(
        self,
        *,
        public_id: str,
        media_type: MediaType,
        mime_type: str,
        expires_in: int,
    ) -> SignedUpload:
        if self.create_error is not None:
            raise self.create_error

        self.signed_uploads.append(
            {
                "public_id": public_id,
                "media_type": media_type,
                "mime_type": mime_type,
                "expires_in": expires_in,
            }
        )
        return SignedUpload(
            upload_url=f"https://upload.test/{public_id}",
            upload_params={"public_id": public_id, "signature": "test-signature"},
        )

    async def get_asset_metadata(
        self,
        *,
        public_id: str,
        media_type: MediaType,
    ) -> dict[str, Any]:
        return {}

    async def delete_asset(
        self,
        *,
        public_id: str,
        media_type: MediaType,
    ) -> None:
        self.deleted.append(public_id)

    async def verify_asset(
        self,
        *,
        public_id: str,
        media_type: MediaType,
        expected_mime_type: str,
        expected_file_format: str | None = None,
    ) -> VerifiedAsset:
        self.verified.append(public_id)

        if self.verify_error is not None:
            raise self.verify_error

        return VerifiedAsset(
            public_id=public_id,
            resource_type=media_type.value,
            mime_type=expected_mime_type,
            file_format=expected_file_format,
            file_size=self.verified_file_size,
            secure_url=f"https://cdn.test/{public_id}",
        )


@pytest.fixture
def fake_storage():
    storage = FakeMediaStorage()
    app.dependency_overrides[get_media_storage] = lambda: storage

    yield storage

    app.dependency_overrides.pop(get_media_storage, None)
