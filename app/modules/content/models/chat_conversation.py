from datetime import datetime
from ipaddress import IPv4Address, IPv6Address
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    Index,
    Integer,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import INET
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from app.core.database.base import Base
from app.core.database.mixins import TimestampMixin, UUIDPrimaryKeyMixin
from app.modules.content.enums import Language

if TYPE_CHECKING:
    from app.modules.content.models.chat_message import ChatMessage


class ChatConversation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "chat_conversations"

    language: Mapped[Language | None] = mapped_column(
        Enum(
            Language,
            name="content_language",
            values_callable=lambda enum: [item.value for item in enum],
            native_enum=False,
            length=5,
            create_constraint=True,
            validate_strings=True,
        ),
        nullable=True,
    )

    ip_address: Mapped[IPv4Address | IPv6Address | None] = mapped_column(
        INET,
        nullable=True,
    )

    user_agent: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    message_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default=text("0"),
        nullable=False,
    )

    last_message_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    messages: Mapped[list["ChatMessage"]] = relationship(
        "ChatMessage",
        back_populates="conversation",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="ChatMessage.position",
        lazy="raise",
    )

    __table_args__ = (
        Index(
            "ix_chat_conversations_created_at",
            text("created_at DESC"),
        ),
        Index(
            "ix_chat_conversations_last_message_at",
            "last_message_at",
        ),
        Index(
            "ix_chat_conversations_ip_address_created_at",
            "ip_address",
            "created_at",
            postgresql_where=text("ip_address IS NOT NULL"),
        ),
        CheckConstraint(
            "message_count >= 0",
            name="ck_chat_conversations_message_count_non_negative",
        ),
    )

    @validates("user_agent")
    def _strip_user_agent(self, _key: str, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None