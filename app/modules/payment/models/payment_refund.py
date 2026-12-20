import uuid
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from app.core.database.base import Base
from app.core.database.mixins import TimestampMixin, UUIDPrimaryKeyMixin
from app.modules.payment.enums import PaymentRefundStatus

if TYPE_CHECKING:
    from app.modules.authentication.models.admin_user import AdminUser
    from app.modules.payment.models.payment_transaction import PaymentTransaction


class PaymentRefund(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "payment_refunds"

    payment_transaction_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey(
            "payment_transactions.id",
            ondelete="RESTRICT",
            name="fk_payment_refunds_payment_transaction_id",
        ),
        nullable=False,
    )

    refund_number: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    idempotency_key: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
    )

    currency: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
    )

    status: Mapped[PaymentRefundStatus] = mapped_column(
        Enum(
            PaymentRefundStatus,
            name="payment_refund_status",
            values_callable=lambda enum: [item.value for item in enum],
            native_enum=False,
            length=30,
            create_constraint=True,
            validate_strings=True,
        ),
        default=PaymentRefundStatus.PENDING,
        server_default=PaymentRefundStatus.PENDING.value,
        nullable=False,
    )

    reason: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    gateway_refund_id: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    failure_code: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    failure_message: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    gateway_response: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB,
        nullable=True,
    )

    requested_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey(
            "admin_users.id",
            ondelete="SET NULL",
            name="fk_payment_refunds_requested_by",
        ),
        nullable=True,
    )

    processed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    payment_transaction: Mapped["PaymentTransaction"] = relationship(
        "PaymentTransaction",
        back_populates="refunds",
        foreign_keys=[payment_transaction_id],
        lazy="raise",
    )

    requester: Mapped["AdminUser | None"] = relationship(
        "AdminUser",
        foreign_keys=[requested_by],
        lazy="raise",
    )

    __table_args__ = (
        Index(
            "uq_payment_refunds_refund_number",
            "refund_number",
            unique=True,
        ),
        Index(
            "uq_payment_refunds_idempotency_key",
            "idempotency_key",
            unique=True,
        ),
        Index(
            "uq_payment_refunds_transaction_gateway_refund",
            "payment_transaction_id",
            "gateway_refund_id",
            unique=True,
            postgresql_where=text("gateway_refund_id IS NOT NULL"),
        ),
        Index(
            "ix_payment_refunds_transaction_created_at",
            "payment_transaction_id",
            text("created_at DESC"),
        ),
        Index(
            "ix_payment_refunds_in_flight_created_at",
            "created_at",
            postgresql_where=text("status IN ('pending', 'processing')"),
        ),
        Index(
            "ix_payment_refunds_requested_by",
            "requested_by",
            postgresql_where=text("requested_by IS NOT NULL"),
        ),
        CheckConstraint(
            "length(trim(refund_number)) > 0",
            name="ck_payment_refunds_refund_number_not_blank",
        ),
        CheckConstraint(
            "length(trim(idempotency_key)) > 0",
            name="ck_payment_refunds_idempotency_key_not_blank",
        ),
        CheckConstraint(
            "amount > 0",
            name="ck_payment_refunds_amount_positive",
        ),
        CheckConstraint(
            "currency ~ '^[A-Z]{3}$'",
            name="ck_payment_refunds_currency_format",
        ),
        CheckConstraint(
            "(status IN ('pending', 'processing')) = (processed_at IS NULL)",
            name="ck_payment_refunds_processed_at_matches_status",
        ),
        CheckConstraint(
            "failure_code IS NULL OR status = 'failed'",
            name="ck_payment_refunds_failure_code_only_when_failed",
        ),
        CheckConstraint(
            "failure_message IS NULL OR status = 'failed'",
            name="ck_payment_refunds_failure_message_only_when_failed",
        ),
        CheckConstraint(
            "gateway_response IS NULL OR jsonb_typeof(gateway_response) = 'object'",
            name="ck_payment_refunds_gateway_response_is_object",
        ),
    )

    @validates("refund_number", "idempotency_key")
    def _strip_required(self, _key: str, value: str) -> str:
        return value.strip()

    @validates("currency")
    def _normalize_currency(self, _key: str, value: str) -> str:
        return value.strip().upper()

    @validates(
        "reason",
        "gateway_refund_id",
        "failure_code",
        "failure_message",
    )
    def _strip_optional(self, _key: str, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None
