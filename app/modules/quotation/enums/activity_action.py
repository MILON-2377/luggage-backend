from enum import StrEnum


class ActivityAction(StrEnum):
    CREATED = "created"
    VERSION_CREATED = "version_created"
    CURRENT_VERSION_CHANGED = "current_version_changed"
    SENT = "sent"
    RESENT = "resent"
    VIEWED = "viewed"
    VALIDITY_EXTENDED = "validity_extended"
    TOKEN_CREATED = "token_created"
    TOKEN_REVOKED = "token_revoked"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    CHANGE_REQUESTED = "change_requested"
    CANCELLED = "cancelled"
    EXPIRED = "expired"
    DELETED = "deleted"
    RESTORED = "restored"
    CHANGE_REQUEST_RESOLVED = "change_request_resolved"
