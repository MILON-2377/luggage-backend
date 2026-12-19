import uuid
from abc import abstractmethod
from datetime import datetime

from app.core.contracts.database.repository import AbstractRepository
from app.modules.content.models.chat_conversation import ChatConversation
from app.modules.content.models.chat_message import ChatMessage


class AbstractChatRepository(AbstractRepository):
    @abstractmethod
    def create_conversation(self, conversation: ChatConversation) -> None:
        raise NotImplementedError

    @abstractmethod
    async def get_conversation_for_update(
        self,
        conversation_id: uuid.UUID,
    ) -> ChatConversation | None:
        raise NotImplementedError

    @abstractmethod
    def add_message(self, message: ChatMessage) -> None:
        raise NotImplementedError

    @abstractmethod
    async def list_recent_messages(
        self,
        conversation_id: uuid.UUID,
        limit: int,
    ) -> list[ChatMessage]:
        raise NotImplementedError

    @abstractmethod
    async def get_message_for_update(
        self,
        conversation_id: uuid.UUID,
        message_id: uuid.UUID,
    ) -> ChatMessage | None:
        raise NotImplementedError

    @abstractmethod
    async def get_token_usage_since(
        self,
        since: datetime,
    ) -> int:
        raise NotImplementedError

    @abstractmethod
    async def delete_inactive_conversations(
        self,
        inactive_before: datetime,
        limit: int,
    ) -> int:
        raise NotImplementedError


    @abstractmethod
    async def get_conversation(
        self,
        conversation_id: uuid.UUID,
    ) -> ChatConversation | None:
        raise NotImplementedError