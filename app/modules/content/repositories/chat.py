import uuid
from datetime import datetime

from sqlalchemy import delete, func, select

from app.core.database.repositories.base import BaseRepository
from app.modules.content.contracts.repositories.chat import AbstractChatRepository
from app.modules.content.enums import ChatMessageRole
from app.modules.content.models.chat_conversation import ChatConversation
from app.modules.content.models.chat_message import ChatMessage


class ChatRepository(
    BaseRepository[ChatConversation],
    AbstractChatRepository,
):
    def create_conversation(self, conversation: ChatConversation) -> None:
        self.session.add(conversation)

    async def get_conversation_for_update(
        self,
        conversation_id: uuid.UUID,
    ) -> ChatConversation | None:
        result = await self.session.execute(
            select(ChatConversation)
            .where(ChatConversation.id == conversation_id)
            .with_for_update()
        )

        return result.scalar_one_or_none()

    def add_message(self, message: ChatMessage) -> None:
        self.session.add(message)

    async def list_recent_messages(
        self,
        conversation_id: uuid.UUID,
        limit: int,
    ) -> list[ChatMessage]:
        result = await self.session.execute(
            select(ChatMessage)
            .where(ChatMessage.conversation_id == conversation_id)
            .order_by(ChatMessage.position.desc())
            .limit(limit)
        )

        messages = list(result.scalars().all())
        messages.reverse()

        return messages

    async def get_message_for_update(
        self,
        conversation_id: uuid.UUID,
        message_id: uuid.UUID,
    ) -> ChatMessage | None:
        result = await self.session.execute(
            select(ChatMessage)
            .where(
                ChatMessage.id == message_id,
                ChatMessage.conversation_id == conversation_id,
            )
            .with_for_update()
        )

        return result.scalar_one_or_none()

    async def get_token_usage_since(
        self,
        since: datetime,
    ) -> int:
        result = await self.session.execute(
            select(
                func.coalesce(
                    func.sum(
                        func.coalesce(ChatMessage.prompt_tokens, 0)
                        + func.coalesce(ChatMessage.completion_tokens, 0)
                    ),
                    0,
                )
            ).where(
                ChatMessage.role == ChatMessageRole.ASSISTANT,
                ChatMessage.created_at >= since,
            )
        )

        return int(result.scalar_one())

    async def delete_inactive_conversations(
        self,
        inactive_before: datetime,
        limit: int,
    ) -> int:
        stale_ids = (
            select(ChatConversation.id)
            .where(ChatConversation.last_message_at < inactive_before)
            .order_by(ChatConversation.last_message_at.asc())
            .limit(limit)
        )

        result = await self.session.execute(
            delete(ChatConversation).where(ChatConversation.id.in_(stale_ids))
        )

        return int(result.rowcount or 0)


    async def get_conversation(
        self,
        conversation_id: uuid.UUID,
    ) -> ChatConversation | None:
        result = await self.session.execute(
            select(ChatConversation).where(ChatConversation.id == conversation_id)
        )

        return result.scalar_one_or_none()