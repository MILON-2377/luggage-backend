from abc import abstractmethod

from app.core.contracts.services.service import AbstractService
from app.modules.content.dtos.chat import (
    ChatCommand,
    ChatResult,
    SubmitChatFeedbackCommand,
)


class AbstractChatService(AbstractService):
    @abstractmethod
    async def chat(
        self,
        command: ChatCommand,
    ) -> ChatResult:
        raise NotImplementedError


    @abstractmethod
    async def submit_feedback(
        self,
        command: SubmitChatFeedbackCommand,
    ) -> None:
        raise NotImplementedError