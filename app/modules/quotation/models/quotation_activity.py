import uuid
from datetime import datetime
from ipaddress import IPv4Address, IPv6Address
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Uuid,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import INET, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database.base import Base
from app.core.database.mixins import UUIDPrimaryKeyMixin
from app.modules.authentication.models.admin_user import AdminUser
from app.modules.quotation.enums.activity_action import ActivityAction
from app.modules.quotation.enums.activity_actor_type import ActivityActorType

if TYPE_CHECKING:
    from app.modules.quotation.models.quotation import Quotation
    from app.modules.quotation.models.quotation_version import QuotationVersion


class QuotationActivity(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "quotation_activities"

    quotation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey(
            "quotations.id",
            ondelete="CASCADE",
            name="fk_quotation_activities_quotation_id",
        ),
        nullable=False,
    )

    quotation_version_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey(
            "quotation_versions.id",
            ondelete="SET NULL",
            name="fk_quotation_activities_quotation_version_id",
        ),
        nullable=True,
    )

    action: Mapped[ActivityAction] = mapped_column(
        Enum(
            ActivityAction,
            name="quotation_activity_action",
            values_callable=lambda enum: [item.value for item in enum],
            native_enum=False,
            length=40,
            create_constraint=True,
            validate_strings=True,
        ),
        nullable=False,
    )

    actor_type: Mapped[ActivityActorType] = mapped_column(
        Enum(
            ActivityActorType,
            name="quotation_activity_actor_type",
            values_callable=lambda enum: [item.value for item in enum],
            native_enum=False,
            length=20,
            create_constraint=True,
            validate_strings=True,
        ),
        nullable=False,
    )

    actor_admin_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey(
            "admin_users.id",
            ondelete="SET NULL",
            name="fk_quotation_activities_actor_admin_id",
        ),
        nullable=True,
    )

    ip_address: Mapped[IPv4Address | IPv6Address | None] = mapped_column(
        INET,
        nullable=True,
    )

    # Extra context, e.g. {"from_status": "draft", "to_status": "sent"}
    metadata_: Mapped[dict[str, Any] | None] = mapped_column(
        "metadata",
        JSONB,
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

    quotation_version: Mapped["QuotationVersion | None"] = relationship(
        "QuotationVersion",
        lazy="raise",
    )

    actor_admin: Mapped["AdminUser | None"] = relationship(
        "AdminUser",
        foreign_keys=[actor_admin_id],
        lazy="raise",
    )

    __table_args__ = (
        Index(
            "ix_quotation_activities_quotation_created_at",
            "quotation_id",
            text("created_at DESC"),
        ),
        Index(
            "ix_quotation_activities_quotation_version_id",
            "quotation_version_id",
            postgresql_where=text("quotation_version_id IS NOT NULL"),
        ),
        Index(
            "ix_quotation_activities_actor_admin_id",
            "actor_admin_id",
            postgresql_where=text("actor_admin_id IS NOT NULL"),
        ),
        Index(
            "ix_quotation_activities_action_created_at",
            "action",
            text("created_at DESC"),
        ),
        CheckConstraint(
            "metadata IS NULL OR jsonb_typeof(metadata) = 'object'",
            name="ck_quotation_activities_metadata_is_object",
        ),
        CheckConstraint(
            "actor_type IN ('admin', 'super_admin') OR actor_admin_id IS NULL",
            name="ck_quotation_activities_admin_id_only_for_admin",
        ),
    )
