from abc import abstractmethod
from collections.abc import AsyncGenerator

from app.core.contracts.services.service import AbstractService
from app.modules.content.dtos.chat import (
    ChatCommand,
    ChatStreamEvent,
    SubmitChatFeedbackCommand,
)


class AbstractChatService(AbstractService):
    @abstractmethod
    def stream_chat(
        self,
        command: ChatCommand,
    ) -> AsyncGenerator[ChatStreamEvent, None]:
        raise NotImplementedError


    @abstractmethod
    async def submit_feedback(
        self,
        command: SubmitChatFeedbackCommand,
    ) -> None:
        raise NotImplementedError