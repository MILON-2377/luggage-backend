import uuid
from datetime import datetime
from ipaddress import IPv4Address, IPv6Address
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    Uuid,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import INET
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from app.core.database.base import Base
from app.core.database.mixins import UUIDPrimaryKeyMixin
from app.modules.authentication.models.admin_user import AdminUser
from app.modules.quotation.enums.change_request_status import ChangeRequestStatus

if TYPE_CHECKING:
    from app.modules.quotation.models.quotation import Quotation
    from app.modules.quotation.models.quotation_version import QuotationVersion


class QuotationChangeRequest(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "quotation_change_requests"

    quotation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey(
            "quotations.id",
            ondelete="CASCADE",
            name="fk_quotation_change_requests_quotation_id",
        ),
        nullable=False,
    )

    quotation_version_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey(
            "quotation_versions.id",
            ondelete="RESTRICT",
            name="fk_quotation_change_requests_quotation_version_id",
        ),
        nullable=False,
    )

    requested_by_name: Mapped[str] = mapped_column(String(255), nullable=False)
    requested_by_email: Mapped[str] = mapped_column(String(255), nullable=False)

    message: Mapped[str] = mapped_column(Text, nullable=False)

    status: Mapped[ChangeRequestStatus] = mapped_column(
        Enum(
            ChangeRequestStatus,
            name="change_request_status",
            values_callable=lambda enum: [item.value for item in enum],
            native_enum=False,
            length=20,
            create_constraint=True,
            validate_strings=True,
        ),
        default=ChangeRequestStatus.OPEN,
        server_default=ChangeRequestStatus.OPEN.value,
        nullable=False,
    )

    ip_address: Mapped[IPv4Address | IPv6Address | None] = mapped_column(
        INET,
        nullable=True,
    )

    user_agent: Mapped[str | None] = mapped_column(Text, nullable=True)

    resolved_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey(
            "admin_users.id",
            ondelete="SET NULL",
            name="fk_quotation_change_requests_resolved_by",
        ),
        nullable=True,
    )

    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    quotation: Mapped["Quotation"] = relationship(
        "Quotation",
        lazy="raise",
    )

    quotation_version: Mapped["QuotationVersion"] = relationship(
        "QuotationVersion",
        foreign_keys=[quotation_version_id],
        lazy="raise",
    )

    resolver: Mapped["AdminUser | None"] = relationship(
        "AdminUser",
        foreign_keys=[resolved_by],
        lazy="raise",
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["quotation_id", "quotation_version_id"],
            ["quotation_versions.quotation_id", "quotation_versions.id"],
            ondelete="RESTRICT",
            name="fk_quotation_change_requests_version_belongs_to_quotation",
        ),
        Index(
            "ix_quotation_change_requests_quotation_created_at",
            "quotation_id",
            text("created_at DESC"),
        ),
        Index(
            "ix_quotation_change_requests_open",
            "created_at",
            postgresql_where=text("status = 'open'"),
        ),
        Index(
            "ix_quotation_change_requests_resolved_by",
            "resolved_by",
            postgresql_where=text("resolved_by IS NOT NULL"),
        ),
        CheckConstraint(
            "length(trim(requested_by_name)) > 0",
            name="ck_quotation_change_requests_name_not_blank",
        ),
        CheckConstraint(
            "requested_by_email = lower(requested_by_email) "
            "AND requested_by_email ~ '^[^@\\s]+@[^@\\s]+$'",
            name="ck_quotation_change_requests_email_format",
        ),
        CheckConstraint(
            "length(trim(message)) > 0",
            name="ck_quotation_change_requests_message_not_blank",
        ),
        CheckConstraint(
            "(status = 'open' AND resolved_at IS NULL) "
            "OR (status <> 'open' AND resolved_at IS NOT NULL)",
            name="ck_quotation_change_requests_resolved_at_matches_status",
        ),
    )

    @validates("requested_by_name", "message")
    def _strip_required(self, _key: str, value: str) -> str:
        return value.strip()

    @validates("requested_by_email")
    def _normalize_email(self, _key: str, value: str) -> str:
        return value.strip().lower()

    @validates("user_agent")
    def _strip_optional(self, _key: str, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None
