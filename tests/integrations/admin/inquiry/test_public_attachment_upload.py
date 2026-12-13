import uuid
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.contracts.storage.errors import MediaStorageError
from app.modules.media.enums import (
    MediaFileRole,
    MediaStatus,
    MediaType,
    StorageLocationStatus,
)
from app.modules.media.models import MediaStorageLocation
from app.modules.media.models.media_asset import MediaAsset
from app.modules.media.models.media_file import MediaFile

from .conftest import (
    PUBLIC_ATTACHMENTS_URL,
    FakeMediaStorage,
    FakeRateLimitStorage,
)

pytestmark = pytest.mark.asyncio

MAX_FILE_SIZE = 10 * 1024 * 1024

ALLOWED_MIME_TYPES = [
    ("image/jpeg", MediaType.IMAGE),
    ("image/png", MediaType.IMAGE),
    ("image/webp", MediaType.IMAGE),
    ("application/pdf", MediaType.DOCUMENT),
    ("application/msword", MediaType.DOCUMENT),
    (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        MediaType.DOCUMENT,
    ),
    ("application/vnd.ms-excel", MediaType.DOCUMENT),
    (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        MediaType.DOCUMENT,
    ),
    ("text/csv", MediaType.DOCUMENT),
]


@pytest.fixture(autouse=True)
def _allow_rate_limit(rate_limit_storage: FakeRateLimitStorage) -> None:
    return None


@pytest.fixture(autouse=True)
def _fake_storage(fake_storage: FakeMediaStorage) -> None:
    return None


def _payload(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "original_filename": "spec-sheet.pdf",
        "mime_type": "application/pdf",
        "file_size": 1024,
    }
    payload.update(overrides)
    return payload


async def _asset(db_session: AsyncSession, asset_id: str) -> MediaAsset:
    result = await db_session.execute(
        select(MediaAsset)
        .where(MediaAsset.id == uuid.UUID(asset_id))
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


class TestCreateAttachmentUploadSuccess:
    async def test_creates_upload(
        self,
        anonymous_client: AsyncClient,
        fake_storage: FakeMediaStorage,
    ) -> None:
        response = await anonymous_client.post(
            PUBLIC_ATTACHMENTS_URL,
            json=_payload(),
        )

        assert response.status_code == 201
        body = response.json()
        assert set(body) == {"media_asset_id", "upload_url", "upload_params"}
        assert body["upload_url"] == f"https://upload.test/media/{body['media_asset_id']}"
        assert body["upload_params"]["public_id"] == f"media/{body['media_asset_id']}"
        assert fake_storage.verified == []

    async def test_response_is_not_cacheable(
        self,
        anonymous_client: AsyncClient,
    ) -> None:
        response = await anonymous_client.post(
            PUBLIC_ATTACHMENTS_URL,
            json=_payload(),
        )

        assert response.headers["Cache-Control"] == "no-store"
        assert response.headers["Pragma"] == "no-cache"

    async def test_persists_pending_anonymous_asset(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
        fake_storage: FakeMediaStorage,
    ) -> None:
        response = await anonymous_client.post(
            PUBLIC_ATTACHMENTS_URL,
            json=_payload(),
        )

        asset_id = response.json()["media_asset_id"]
        asset = await _asset(db_session, asset_id)
        media_file = await _file(db_session, asset_id)
        location = await _location(db_session, media_file.id)

        assert asset.original_filename == "spec-sheet.pdf"
        assert asset.media_type == MediaType.DOCUMENT
        assert asset.status == MediaStatus.PENDING
        assert asset.uploaded_by is None
        assert asset.deleted_at is None

        assert media_file.file_role == MediaFileRole.ORIGINAL
        assert media_file.mime_type == "application/pdf"
        assert media_file.file_size == 1024
        assert media_file.file_format == "pdf"

        assert location.status == StorageLocationStatus.PENDING
        assert location.is_primary is False
        assert location.storage_key == f"media/{asset_id}"
        assert location.storage_provider == fake_storage.provider
        assert location.storage_url is None

    async def test_signs_upload_with_server_side_values(
        self,
        anonymous_client: AsyncClient,
        fake_storage: FakeMediaStorage,
    ) -> None:
        response = await anonymous_client.post(
            PUBLIC_ATTACHMENTS_URL,
            json=_payload(),
        )

        asset_id = response.json()["media_asset_id"]
        assert fake_storage.signed_uploads == [
            {
                "public_id": f"media/{asset_id}",
                "media_type": MediaType.DOCUMENT,
                "mime_type": "application/pdf",
                "expires_in": settings.MEDIA_UPLOAD_EXPIRES_SECONDS,
            }
        ]

    @pytest.mark.parametrize(
        ("mime_type", "expected_media_type"),
        ALLOWED_MIME_TYPES,
        ids=[mime for mime, _ in ALLOWED_MIME_TYPES],
    )
    async def test_allowed_mime_types_derive_media_type(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
        mime_type: str,
        expected_media_type: MediaType,
    ) -> None:
        response = await anonymous_client.post(
            PUBLIC_ATTACHMENTS_URL,
            json=_payload(mime_type=mime_type),
        )

        assert response.status_code == 201
        asset = await _asset(db_session, response.json()["media_asset_id"])
        assert asset.media_type == expected_media_type

    async def test_mime_type_is_normalized(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
    ) -> None:
        response = await anonymous_client.post(
            PUBLIC_ATTACHMENTS_URL,
            json=_payload(mime_type="  Application/PDF  "),
        )

        assert response.status_code == 201
        media_file = await _file(db_session, response.json()["media_asset_id"])
        assert media_file.mime_type == "application/pdf"

    async def test_filename_is_trimmed(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
    ) -> None:
        response = await anonymous_client.post(
            PUBLIC_ATTACHMENTS_URL,
            json=_payload(original_filename="  spec sheet.pdf  "),
        )

        assert response.status_code == 201
        asset = await _asset(db_session, response.json()["media_asset_id"])
        assert asset.original_filename == "spec sheet.pdf"

    @pytest.mark.parametrize("file_size", [1, MAX_FILE_SIZE])
    async def test_file_size_boundaries_are_accepted(
        self,
        anonymous_client: AsyncClient,
        file_size: int,
    ) -> None:
        response = await anonymous_client.post(
            PUBLIC_ATTACHMENTS_URL,
            json=_payload(file_size=file_size),
        )

        assert response.status_code == 201

    async def test_each_upload_gets_its_own_asset(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
    ) -> None:
        first = await anonymous_client.post(PUBLIC_ATTACHMENTS_URL, json=_payload())
        second = await anonymous_client.post(PUBLIC_ATTACHMENTS_URL, json=_payload())

        assert first.json()["media_asset_id"] != second.json()["media_asset_id"]
        assert await _count(db_session, MediaAsset) == 2

    async def test_does_not_require_authentication(
        self,
        anonymous_client: AsyncClient,
    ) -> None:
        response = await anonymous_client.post(
            PUBLIC_ATTACHMENTS_URL,
            json=_payload(),
        )

        assert response.status_code == 201


class TestCreateAttachmentUploadValidation:
    @pytest.mark.parametrize(
        "mime_type",
        [
            "video/mp4",
            "text/html",
            "image/svg+xml",
            "image/gif",
            "application/zip",
            "application/x-msdownload",
            "application/javascript",
            "not-a-mime",
            "image/png; charset=utf-8",
            "",
            "x" * 101,
        ],
    )
    async def test_disallowed_mime_type(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
        fake_storage: FakeMediaStorage,
        mime_type: str,
    ) -> None:
        response = await anonymous_client.post(
            PUBLIC_ATTACHMENTS_URL,
            json=_payload(mime_type=mime_type),
        )

        assert response.status_code == 422
        assert await _count(db_session, MediaAsset) == 0
        assert fake_storage.signed_uploads == []

    @pytest.mark.parametrize(
        "file_size",
        [0, -1, MAX_FILE_SIZE + 1, "abc", None],
    )
    async def test_invalid_file_size(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
        file_size: Any,
    ) -> None:
        response = await anonymous_client.post(
            PUBLIC_ATTACHMENTS_URL,
            json=_payload(file_size=file_size),
        )

        assert response.status_code == 422
        assert await _count(db_session, MediaAsset) == 0

    @pytest.mark.parametrize(
        "filename",
        [
            "",
            "   ",
            "x" * 256,
            "folder/file.pdf",
            "..\\file.pdf",
            "../file.pdf",
            "bad\x00name.pdf",
            "bad\nname.pdf",
            None,
        ],
    )
    async def test_invalid_filename(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
        filename: Any,
    ) -> None:
        response = await anonymous_client.post(
            PUBLIC_ATTACHMENTS_URL,
            json=_payload(original_filename=filename),
        )

        assert response.status_code == 422
        assert await _count(db_session, MediaAsset) == 0

    @pytest.mark.parametrize(
        "missing_field",
        ["original_filename", "mime_type", "file_size"],
    )
    async def test_required_fields(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
        missing_field: str,
    ) -> None:
        payload = _payload()
        payload.pop(missing_field)

        response = await anonymous_client.post(PUBLIC_ATTACHMENTS_URL, json=payload)

        assert response.status_code == 422
        assert await _count(db_session, MediaAsset) == 0

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("media_type", "video"),
            ("media_type", "image"),
            ("uploaded_by", str(uuid.uuid4())),
            ("status", "ready"),
            ("storage_key", "media/hacked"),
            ("unexpected", "value"),
        ],
    )
    async def test_client_cannot_set_server_fields(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
        field: str,
        value: Any,
    ) -> None:
        response = await anonymous_client.post(
            PUBLIC_ATTACHMENTS_URL,
            json=_payload(**{field: value}),
        )

        assert response.status_code == 422
        assert await _count(db_session, MediaAsset) == 0

    async def test_empty_body(self, anonymous_client: AsyncClient) -> None:
        response = await anonymous_client.post(PUBLIC_ATTACHMENTS_URL)

        assert response.status_code == 422


class TestCreateAttachmentUploadProviderFailure:
    async def test_provider_failure_persists_nothing(
        self,
        anonymous_client: AsyncClient,
        db_session: AsyncSession,
        fake_storage: FakeMediaStorage,
    ) -> None:
        fake_storage.create_error = MediaStorageError("Provider unavailable.")

        response = await anonymous_client.post(
            PUBLIC_ATTACHMENTS_URL,
            json=_payload(),
        )

        assert response.status_code == 502
        assert await _count(db_session, MediaAsset) == 0
        assert await _count(db_session, MediaFile) == 0
        assert await _count(db_session, MediaStorageLocation) == 0


class TestCreateAttachmentUploadRateLimit:
    async def test_uses_attachment_upload_policy_per_ip(
        self,
        anonymous_client: AsyncClient,
        rate_limit_storage: FakeRateLimitStorage,
    ) -> None:
        await anonymous_client.post(PUBLIC_ATTACHMENTS_URL, json=_payload())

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
        rate_limit_storage.allowed = False

        response = await anonymous_client.post(
            PUBLIC_ATTACHMENTS_URL,
            json=_payload(),
        )

        assert response.status_code == 429
        assert "Retry-After" in response.headers
        assert await _count(db_session, MediaAsset) == 0
        assert fake_storage.signed_uploads == []