import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Uuid,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from app.core.database.base import Base
from app.core.database.mixins import UUIDPrimaryKeyMixin
from app.modules.payment.enums import PaymentGateway

if TYPE_CHECKING:
    from app.modules.payment.models.payment_request import PaymentRequest
    from app.modules.payment.models.payment_transaction import PaymentTransaction


class PaymentEvent(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "payment_events"

    payment_request_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey(
            "payment_requests.id",
            ondelete="RESTRICT",
            name="fk_payment_events_payment_request_id",
        ),
        nullable=True,
    )

    payment_transaction_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey(
            "payment_transactions.id",
            ondelete="RESTRICT",
            name="fk_payment_events_payment_transaction_id",
        ),
        nullable=True,
    )

    payment_gateway: Mapped[PaymentGateway] = mapped_column(
        Enum(
            PaymentGateway,
            name="payment_event_gateway",
            values_callable=lambda enum: [item.value for item in enum],
            native_enum=False,
            length=50,
            create_constraint=True,
            validate_strings=True,
        ),
        nullable=False,
    )

    gateway_event_id: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    event_type: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    event_data: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
    )

    signature_verified: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default=text("false"),
        nullable=False,
    )

    attempt_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default=text("0"),
        nullable=False,
    )

    processing_error: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    processed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    payment_request: Mapped["PaymentRequest | None"] = relationship(
        "PaymentRequest",
        back_populates="events",
        foreign_keys=[payment_request_id],
        lazy="raise",
    )

    payment_transaction: Mapped["PaymentTransaction | None"] = relationship(
        "PaymentTransaction",
        back_populates="events",
        foreign_keys=[payment_transaction_id],
        lazy="raise",
    )

    __table_args__ = (
        Index(
            "uq_payment_events_gateway_event_id",
            "payment_gateway",
            "gateway_event_id",
            unique=True,
            postgresql_where=text("gateway_event_id IS NOT NULL"),
        ),
        Index(
            "ix_payment_events_request_created_at",
            "payment_request_id",
            "created_at",
            postgresql_where=text("payment_request_id IS NOT NULL"),
        ),
        Index(
            "ix_payment_events_transaction_id",
            "payment_transaction_id",
            postgresql_where=text("payment_transaction_id IS NOT NULL"),
        ),
        Index(
            "ix_payment_events_unprocessed_created_at",
            "created_at",
            postgresql_where=text("processed_at IS NULL AND signature_verified"),
        ),
        CheckConstraint(
            "length(trim(event_type)) > 0",
            name="ck_payment_events_event_type_not_blank",
        ),
        CheckConstraint(
            "jsonb_typeof(event_data) = 'object'",
            name="ck_payment_events_event_data_is_object",
        ),
        CheckConstraint(
            "processed_at IS NULL OR signature_verified",
            name="ck_payment_events_processed_requires_verified",
        ),
        CheckConstraint(
            "attempt_count >= 0",
            name="ck_payment_events_attempt_count_non_negative",
        ),
    )

    @validates("event_type")
    def _strip_event_type(self, _key: str, value: str) -> str:
        return value.strip()

    @validates("gateway_event_id", "processing_error")
    def _strip_optional(self, _key: str, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None