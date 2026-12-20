import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Uuid,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database.base import Base
from app.core.database.mixins import UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.modules.authentication.models.admin_user import AdminUser
    from app.modules.payment.models.payment_request import PaymentRequest


class PaymentAccessToken(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "payment_access_tokens"

    payment_request_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey(
            "payment_requests.id",
            ondelete="CASCADE",
            name="fk_payment_access_tokens_payment_request_id",
        ),
        nullable=False,
    )

    token_hash: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    last_accessed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey(
            "admin_users.id",
            ondelete="SET NULL",
            name="fk_payment_access_tokens_created_by",
        ),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    payment_request: Mapped["PaymentRequest"] = relationship(
        "PaymentRequest",
        foreign_keys=[payment_request_id],
        lazy="raise",
    )

    creator: Mapped["AdminUser | None"] = relationship(
        "AdminUser",
        foreign_keys=[created_by],
        lazy="raise",
    )

    __table_args__ = (
        Index(
            "uq_payment_access_tokens_token_hash",
            "token_hash",
            unique=True,
        ),
        Index(
            "ix_payment_access_tokens_active_by_request",
            "payment_request_id",
            "expires_at",
            postgresql_where=text("revoked_at IS NULL"),
        ),
        Index(
            "ix_payment_access_tokens_expires_at",
            "expires_at",
        ),
        Index(
            "ix_payment_access_tokens_created_by",
            "created_by",
            postgresql_where=text("created_by IS NOT NULL"),
        ),
        CheckConstraint(
            "token_hash ~ '^[a-f0-9]{64}$'",
            name="ck_payment_access_tokens_token_hash_format",
        ),
        CheckConstraint(
            "expires_at > created_at",
            name="ck_payment_access_tokens_expires_after_created",
        ),
        CheckConstraint(
            "revoked_at IS NULL OR revoked_at >= created_at",
            name="ck_payment_access_tokens_revoked_after_created",
        ),
    )