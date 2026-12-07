import uuid
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.modules.media.enums import MediaStatus, MediaType

MAX_ATTACHMENT_FILE_SIZE = 10 * 1024 * 1024

MIME_TYPE_PATTERN = r"^[a-z0-9.+-]+/[a-z0-9.+-]+$"

PUBLIC_ATTACHMENT_MEDIA_TYPES: dict[str, MediaType] = {
    "image/jpeg": MediaType.IMAGE,
    "image/png": MediaType.IMAGE,
    "image/webp": MediaType.IMAGE,
    "application/pdf": MediaType.DOCUMENT,
    "application/msword": MediaType.DOCUMENT,
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": (
        MediaType.DOCUMENT
    ),
    "application/vnd.ms-excel": MediaType.DOCUMENT,
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": (
        MediaType.DOCUMENT
    ),
    "text/csv": MediaType.DOCUMENT,
}

FORBIDDEN_FILENAME_CHARACTERS = frozenset("/\\")


class CreatePublicInquiryAttachmentUploadRequest(BaseModel):
    original_filename: Annotated[str, Field(min_length=1, max_length=255)]
    mime_type: Annotated[
        str,
        Field(min_length=3, max_length=100, pattern=MIME_TYPE_PATTERN),
    ]
    file_size: Annotated[int, Field(gt=0, le=MAX_ATTACHMENT_FILE_SIZE)]

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )

    @field_validator("original_filename")
    @classmethod
    def _validate_filename(cls, value: str) -> str:
        if any(char in FORBIDDEN_FILENAME_CHARACTERS for char in value):
            raise ValueError("original_filename must not contain path separators.")

        if any(ord(char) < 32 or ord(char) == 127 for char in value):
            raise ValueError("original_filename must not contain control characters.")

        return value

    @field_validator("mime_type", mode="before")
    @classmethod
    def _normalize_mime_type(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @field_validator("mime_type")
    @classmethod
    def _validate_mime_type(cls, value: str) -> str:
        if value not in PUBLIC_ATTACHMENT_MEDIA_TYPES:
            raise ValueError("This file type is not allowed.")
        return value

    @property
    def media_type(self) -> MediaType:
        return PUBLIC_ATTACHMENT_MEDIA_TYPES[self.mime_type]


class CreatePublicInquiryAttachmentUploadResponse(BaseModel):
    media_asset_id: uuid.UUID
    upload_url: str
    upload_params: dict[str, str]

    model_config = ConfigDict(frozen=True, from_attributes=True)


class ConfirmPublicInquiryAttachmentResponse(BaseModel):
    media_asset_id: uuid.UUID
    status: MediaStatus

    model_config = ConfigDict(frozen=True, from_attributes=True)
