from typing import Annotated

from fastapi import Depends

from app.core.config import Settings, settings
from app.core.generators.dependencies import IDGeneratorDep
from app.core.llm.dependencies import LLMClientDep
from app.modules.content.contracts.services.chat import AbstractChatService
from app.modules.content.dependencies.uow import open_content_uow
from app.modules.content.services.chat import ChatService


def get_chat_settings() -> Settings:
    return settings


def get_chat_service(
    id_generator: IDGeneratorDep,
    llm_client: LLMClientDep,
    chat_settings: Annotated[Settings, Depends(get_chat_settings)],
) -> AbstractChatService:
    return ChatService(
        uow_factory=open_content_uow,
        id_generator=id_generator,
        llm_client=llm_client,
        settings=chat_settings,
    )


ChatServiceDep = Annotated[
    AbstractChatService,
    Depends(get_chat_service),
]