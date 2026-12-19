import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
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
from app.modules.content.enums import ChatFeedback, ChatMessageRole

if TYPE_CHECKING:
    from app.modules.content.models.chat_conversation import ChatConversation


class ChatMessage(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "chat_messages"

    conversation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey(
            "chat_conversations.id",
            ondelete="CASCADE",
            name="fk_chat_messages_conversation_id",
        ),
        nullable=False,
    )

    position: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    role: Mapped[ChatMessageRole] = mapped_column(
        Enum(
            ChatMessageRole,
            name="chat_message_role",
            values_callable=lambda enum: [item.value for item in enum],
            native_enum=False,
            length=20,
            create_constraint=True,
            validate_strings=True,
        ),
        nullable=False,
    )

    content: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    provider: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )

    model: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    prompt_tokens: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    completion_tokens: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    tool_calls: Mapped[list[dict[str, Any]] | None] = mapped_column(
        JSONB(none_as_null=True),
        nullable=True,
    )

    feedback: Mapped[ChatFeedback | None] = mapped_column(
        Enum(
            ChatFeedback,
            name="chat_feedback",
            values_callable=lambda enum: [item.value for item in enum],
            native_enum=False,
            length=20,
            create_constraint=True,
            validate_strings=True,
        ),
        nullable=True,
    )

    feedback_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    conversation: Mapped["ChatConversation"] = relationship(
        "ChatConversation",
        back_populates="messages",
        lazy="raise",
    )

    __table_args__ = (
        Index(
            "uq_chat_messages_conversation_position",
            "conversation_id",
            "position",
            unique=True,
        ),
        Index(
            "ix_chat_messages_feedback_created_at",
            "feedback",
            text("created_at DESC"),
            postgresql_where=text("feedback IS NOT NULL"),
        ),
        CheckConstraint(
            "position > 0",
            name="ck_chat_messages_position_positive",
        ),
        CheckConstraint(
            "length(trim(content)) > 0",
            name="ck_chat_messages_content_not_blank",
        ),
        CheckConstraint(
            "prompt_tokens IS NULL OR prompt_tokens >= 0",
            name="ck_chat_messages_prompt_tokens_non_negative",
        ),
        CheckConstraint(
            "completion_tokens IS NULL OR completion_tokens >= 0",
            name="ck_chat_messages_completion_tokens_non_negative",
        ),
        CheckConstraint(
            "tool_calls IS NULL OR jsonb_typeof(tool_calls) = 'array'",
            name="ck_chat_messages_tool_calls_is_array",
        ),
        CheckConstraint(
            "role = 'assistant' OR (provider IS NULL AND model IS NULL "
            "AND prompt_tokens IS NULL AND completion_tokens IS NULL "
            "AND tool_calls IS NULL AND feedback IS NULL)",
            name="ck_chat_messages_generation_fields_assistant_only",
        ),
        CheckConstraint(
            "(feedback IS NULL) = (feedback_at IS NULL)",
            name="ck_chat_messages_feedback_fields_together",
        ),
    )

    @validates("content")
    def _strip_content(self, _key: str, value: str) -> str:
        return value.strip()

    @validates("provider", "model")
    def _strip_optional(self, _key: str, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None