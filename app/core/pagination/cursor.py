import base64
import hashlib
import json
import uuid
from dataclasses import dataclass
from typing import Any

from app.core.errors.base import AppError

CURSOR_VERSION = 1
MAX_CURSOR_LENGTH = 512

CursorKey = str | int


class InvalidCursorError(AppError):
    status_code = 400
    error_code = "INVALID_CURSOR"
    default_message = "The pagination cursor is invalid."


@dataclass(frozen=True, slots=True)
class CursorPayload:
    sort: str
    direction: str
    key: CursorKey
    id: uuid.UUID
    filter_hash: str


def build_filter_hash(**filters: Any) -> str:
    canonical = json.dumps(
        filters,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]


def encode_cursor(payload: CursorPayload) -> str:
    raw = json.dumps(
        {
            "v": CURSOR_VERSION,
            "s": payload.sort,
            "d": payload.direction,
            "k": payload.key,
            "i": str(payload.id),
            "f": payload.filter_hash,
        },
        separators=(",", ":"),
    ).encode("utf-8")

    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def decode_cursor(
    token: str,
    *,
    sort: str,
    direction: str,
    filter_hash: str,
) -> CursorPayload:
    if not token or len(token) > MAX_CURSOR_LENGTH:
        raise InvalidCursorError()

    try:
        padded = token + "=" * (-len(token) % 4)
        data = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")))
    except ValueError:
        raise InvalidCursorError() from None

    if not isinstance(data, dict) or data.get("v") != CURSOR_VERSION:
        raise InvalidCursorError()

    key = data.get("k")
    raw_id = data.get("i")

    if (
        isinstance(key, bool)
        or not isinstance(key, (str, int))
        or not isinstance(raw_id, str)
    ):
        raise InvalidCursorError()

    try:
        cursor_id = uuid.UUID(raw_id)
    except ValueError:
        raise InvalidCursorError() from None

    if (
        data.get("s") != sort
        or data.get("d") != direction
        or data.get("f") != filter_hash
    ):
        raise InvalidCursorError()

    return CursorPayload(
        sort=sort,
        direction=direction,
        key=key,
        id=cursor_id,
        filter_hash=filter_hash,
    )
