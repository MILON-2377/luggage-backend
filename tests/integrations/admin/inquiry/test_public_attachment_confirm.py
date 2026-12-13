import uuid
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.contracts.storage.errors import (
    AssetMimeTypeMismatchError,
    AssetNotFoundError,
)
from app.modules.authentication.models import AdminUser
from app.modules.inquiry.models.inquiry import Inquiry
from app.modules.inquiry.models.inquiry_attachment import InquiryAttachment
from app.modules.media.enums import MediaStatus, MediaType, StorageLocationStatus
from app.modules.media.models import MediaStorageLocation
from app.modules.media.models.media_asset import MediaAsset
from app.modules.media.models.media_file import MediaFile

from .conftest import (
    PUBLIC_ATTACHMENTS_URL,
    PUBLIC_INQUIRIES_URL,
    FakeMediaStorage,
    FakeRateLimitStorage,
    utc,
)

pytestmark = pytest.mark.asyncio


@pytest.fixture(autouse=True)
def _allow_rate_limit(rate_limit_storage: FakeRateLimitStorage) -> None:
    return None


@pytest.fixture(autouse=True)
def _fake_storage(fake_storage: FakeMediaStorage) -> None:
    return None


def _confirm_url(asset_id: uuid.UUID | str) -> str:
    return f"{PUBLIC_ATTACHMENTS_URL}/{asset_id}/confirm"


def _upload_payload(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "original_filename": "spec-sheet.pdf",
        "mime_type": "application/pdf",
        "file_size": 1024,
    }
    payload.update(overrides)
    return payload


def _inquiry_payload(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "customer_name": "Jane Buyer",
        "email": "jane@acme.com",
        "message": "Please send a quote for 500 units.",
    }
    payload.update(overrides)
    return payload


async def _create_upload(client: AsyncClient) -> str:
    response = await client.post(PUBLIC_ATTACHMENTS_URL, json=_upload_payload())
    assert response.status_code == 201
    return response.json()["media_asset_id"]


async def _seed_asset(
    db_session: AsyncSession,
    **overrides: Any,
) -> MediaAsset:
    values: dict[str, Any] = {
        "id": uuid.uuid4(),
        "original_filename": "seeded.pdf",
        "media_type": MediaType.DOCUMENT,
        "status": MediaStatus.PENDING,
    }
    values.update(overrides)

    asset = MediaAsset(**values)
    db_session.add(asset)
    await db_session.commit()
    return asset


async def _asset(
    db_session: AsyncSession,
    asset_id: uuid.UUID | str,
) -> MediaAsset:
    if isinstance(asset_id, str):
        asset_id = uuid.UUID(asset_id)

    result = await db_session.execute(
        select(MediaAsset)
        .where(MediaAsset.id == asset_id)
        .execution_options(populate_existing=True)
    )
    return result.scalar_one()


async def _file(db_session: AsyncSession, asset_id: str) -> MediaFile:
    result = await db_session.execute(
        select(MediaFile)
        .where(MediaFile.media_asset_id == uuid.UUID(asset_id))
        .execution_options(populate_existing=True)
    )
    return result.scalar_one()


async def _location(
    db_session: AsyncSession,
    media_file_id: uuid.UUID,
) -> MediaStorageLocation:
    result = await db_session.execute(
        select(MediaStorageLocation)
        .where(MediaStorageLocation.media_file_id == media_file_id)
        .execution_options(populate_existing=True)
    )
    return result.scalar_one()


async def _count(db_session: AsyncSession, model: type) -> int:
    result = await db_session.execute(select(func.count()).select_from(model))
    return result.scalar_one()


class TestConfirmAttachmentSuccess:
    async def test_confirms_upload(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
        fake_storage: FakeMediaStorage,
    ) -> None:
        asset_id = await _create_upload(anonymous_client)

        response = await anonymous_client.post(_confirm_url(asset_id))

        assert response.status_code == 200
        assert response.json() == {
            "media_asset_id": asset_id,
            "status": "ready",
        }
        assert fake_storage.verified == [f"media/{asset_id}"]

        asset = await _asset(db_session, asset_id)
        assert asset.status == MediaStatus.READY
        assert asset.uploaded_by is None

    async def test_response_does_not_expose_storage_details(
        self,
        anonymous_client: AsyncClient,
    ) -> None:
        asset_id = await _create_upload(anonymous_client)

        response = await anonymous_client.post(_confirm_url(asset_id))

        assert set(response.json()) == {"media_asset_id", "status"}

    async def test_response_is_not_cacheable(
        self,
        anonymous_client: AsyncClient,
    ) -> None:
        asset_id = await _create_upload(anonymous_client)

        response = await anonymous_client.post(_confirm_url(asset_id))

        assert response.headers["Cache-Control"] == "no-store"
        assert response.headers["Pragma"] == "no-cache"

    async def test_marks_storage_location_ready_and_primary(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
        fake_storage: FakeMediaStorage,
    ) -> None:
        fake_storage.verified_file_size = 4096
        asset_id = await _create_upload(anonymous_client)

        await anonymous_client.post(_confirm_url(asset_id))

        media_file = await _file(db_session, asset_id)
        location = await _location(db_session, media_file.id)
        assert media_file.file_size == 4096
        assert location.status == StorageLocationStatus.READY
        assert location.is_primary is True
        assert location.storage_url == f"https://cdn.test/media/{asset_id}"

    async def test_does_not_require_authentication(
        self,
        anonymous_client: AsyncClient,
    ) -> None:
        asset_id = await _create_upload(anonymous_client)

        response = await anonymous_client.post(_confirm_url(asset_id))

        assert response.status_code == 200

    async def test_confirming_twice_is_rejected(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
    ) -> None:
        asset_id = await _create_upload(anonymous_client)

        first = await anonymous_client.post(_confirm_url(asset_id))
        second = await anonymous_client.post(_confirm_url(asset_id))

        assert first.status_code == 200
        assert 400 <= second.status_code < 500
        assert (await _asset(db_session, asset_id)).status == MediaStatus.READY

    async def test_retry_succeeds_after_file_was_not_yet_uploaded(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
        fake_storage: FakeMediaStorage,
    ) -> None:
        asset_id = await _create_upload(anonymous_client)
        fake_storage.verify_error = AssetNotFoundError(f"media/{asset_id}")

        first = await anonymous_client.post(_confirm_url(asset_id))

        assert first.status_code == 404
        assert (await _asset(db_session, asset_id)).status == MediaStatus.PENDING

        fake_storage.verify_error = None
        second = await anonymous_client.post(_confirm_url(asset_id))

        assert second.status_code == 200
        assert (await _asset(db_session, asset_id)).status == MediaStatus.READY


class TestConfirmAttachmentOwnership:
    async def test_unknown_asset(
        self,
        anonymous_client: AsyncClient,
        fake_storage: FakeMediaStorage,
    ) -> None:
        response = await anonymous_client.post(_confirm_url(uuid.uuid4()))

        assert response.status_code == 404
        assert fake_storage.verified == []

    async def test_admin_uploaded_asset_is_not_found(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
        admin: AdminUser,
        fake_storage: FakeMediaStorage,
    ) -> None:
        asset = await _seed_asset(db_session, uploaded_by=admin.id)

        response = await anonymous_client.post(_confirm_url(asset.id))

        assert response.status_code == 404
        assert fake_storage.verified == []
        assert (await _asset(db_session, asset.id)).status == MediaStatus.PENDING

    async def test_admin_and_unknown_assets_look_the_same(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
        admin: AdminUser,
    ) -> None:
        asset = await _seed_asset(db_session, uploaded_by=admin.id)

        admin_owned = await anonymous_client.post(_confirm_url(asset.id))
        unknown = await anonymous_client.post(_confirm_url(uuid.uuid4()))

        assert admin_owned.status_code == unknown.status_code == 404
        assert set(admin_owned.json()) == set(unknown.json())

    async def test_soft_deleted_asset_is_not_found(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
        fake_storage: FakeMediaStorage,
    ) -> None:
        asset = await _seed_asset(db_session, deleted_at=utc(2026, 1, 1))

        response = await anonymous_client.post(_confirm_url(asset.id))

        assert response.status_code == 404
        assert fake_storage.verified == []


class TestConfirmAttachmentVerificationFailure:
    async def test_mime_type_mismatch_marks_asset_failed(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
        fake_storage: FakeMediaStorage,
    ) -> None:
        asset_id = await _create_upload(anonymous_client)
        fake_storage.verify_error = AssetMimeTypeMismatchError(
            expected="application/pdf",
            actual="image/png",
        )

        response = await anonymous_client.post(_confirm_url(asset_id))

        assert response.status_code == 422

        asset = await _asset(db_session, asset_id)
        media_file = await _file(db_session, asset_id)
        location = await _location(db_session, media_file.id)
        assert asset.status == MediaStatus.FAILED
        assert location.status == StorageLocationStatus.FAILED
        assert location.is_primary is False
        assert fake_storage.deleted == [f"media/{asset_id}"]

    async def test_invalid_reported_file_size_marks_asset_failed(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
        fake_storage: FakeMediaStorage,
    ) -> None:
        asset_id = await _create_upload(anonymous_client)
        fake_storage.verified_file_size = 0

        response = await anonymous_client.post(_confirm_url(asset_id))

        assert response.status_code == 422
        assert (await _asset(db_session, asset_id)).status == MediaStatus.FAILED
        assert fake_storage.deleted == [f"media/{asset_id}"]

    async def test_failed_asset_cannot_be_confirmed_again(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
        fake_storage: FakeMediaStorage,
    ) -> None:
        asset_id = await _create_upload(anonymous_client)
        fake_storage.verify_error = AssetMimeTypeMismatchError(
            expected="application/pdf",
            actual="image/png",
        )
        await anonymous_client.post(_confirm_url(asset_id))

        fake_storage.verify_error = None
        response = await anonymous_client.post(_confirm_url(asset_id))

        assert 400 <= response.status_code < 500
        assert (await _asset(db_session, asset_id)).status == MediaStatus.FAILED


class TestConfirmAttachmentValidation:
    @pytest.mark.parametrize("asset_id", ["not-a-uuid", "123", "null"])
    async def test_invalid_uuid(
        self,
        anonymous_client: AsyncClient,
        asset_id: str,
    ) -> None:
        response = await anonymous_client.post(_confirm_url(asset_id))

        assert response.status_code == 422


class TestConfirmAttachmentRateLimit:
    async def test_uses_attachment_upload_policy_per_ip(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
        rate_limit_storage: FakeRateLimitStorage,
    ) -> None:
        asset = await _seed_asset(db_session)

        await anonymous_client.post(_confirm_url(asset.id))

        assert len(rate_limit_storage.keys) == 1
        assert rate_limit_storage.keys[0].startswith(
            "inquiry_attachment_upload:ip:"
        )

    async def test_rejects_when_limit_is_exceeded(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
        fake_storage: FakeMediaStorage,
        rate_limit_storage: FakeRateLimitStorage,
    ) -> None:
        asset = await _seed_asset(db_session)
        rate_limit_storage.allowed = False

        response = await anonymous_client.post(_confirm_url(asset.id))

        assert response.status_code == 429
        assert fake_storage.verified == []
        assert (await _asset(db_session, asset.id)).status == MediaStatus.PENDING

    async def test_limit_applies_before_ownership_check(
        self,
        anonymous_client: AsyncClient,
        rate_limit_storage: FakeRateLimitStorage,
    ) -> None:
        rate_limit_storage.allowed = False

        response = await anonymous_client.post(_confirm_url(uuid.uuid4()))

        assert response.status_code == 429


class TestPublicAttachmentFlow:
    async def test_upload_confirm_and_attach_to_inquiry(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
    ) -> None:
        asset_id = await _create_upload(anonymous_client)
        confirmed = await anonymous_client.post(_confirm_url(asset_id))
        assert confirmed.status_code == 200

        response = await anonymous_client.post(
            PUBLIC_INQUIRIES_URL,
            json=_inquiry_payload(attachment_ids=[asset_id]),
        )

        assert response.status_code == 201
        rows = (
            await db_session.execute(
                select(
                    InquiryAttachment.media_asset_id,
                    InquiryAttachment.file_name,
                ).where(InquiryAttachment.inquiry_id == uuid.UUID(response.json()["inquiry_id"]))
            )
        ).all()
        assert [(str(row.media_asset_id), row.file_name) for row in rows] == [
            (asset_id, "spec-sheet.pdf")
        ]

    async def test_unconfirmed_upload_cannot_be_attached(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
    ) -> None:
        asset_id = await _create_upload(anonymous_client)

        response = await anonymous_client.post(
            PUBLIC_INQUIRIES_URL,
            json=_inquiry_payload(attachment_ids=[asset_id]),
        )

        assert response.status_code == 422
        assert await _count(db_session, Inquiry) == 0

    async def test_failed_upload_cannot_be_attached(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
        fake_storage: FakeMediaStorage,
    ) -> None:
        asset_id = await _create_upload(anonymous_client)
        fake_storage.verify_error = AssetMimeTypeMismatchError(
            expected="application/pdf",
            actual="image/png",
        )
        await anonymous_client.post(_confirm_url(asset_id))

        response = await anonymous_client.post(
            PUBLIC_INQUIRIES_URL,
            json=_inquiry_payload(attachment_ids=[asset_id]),
        )

        assert response.status_code == 422
        assert await _count(db_session, Inquiry) == 0

    async def test_admin_uploaded_ready_asset_cannot_be_attached(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
        admin: AdminUser,
    ) -> None:
        asset = await _seed_asset(
            db_session,
            status=MediaStatus.READY,
            uploaded_by=admin.id,
        )

        response = await anonymous_client.post(
            PUBLIC_INQUIRIES_URL,
            json=_inquiry_payload(attachment_ids=[str(asset.id)]),
        )

        assert response.status_code == 404
        assert await _count(db_session, Inquiry) == 0