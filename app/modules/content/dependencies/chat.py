from typing import Annotated

from fastapi import Depends

from app.core.config import Settings, settings
from app.core.database.unit_of_work import UnitOfWork
from app.core.generators.dependencies import IDGeneratorDep
from app.core.llm.dependencies import LLMClientDep
from app.modules.content.contracts.services.chat import AbstractChatService
from app.modules.content.dependencies.uow import get_content_uow
from app.modules.content.services.chat import ChatService


def get_chat_settings() -> Settings:
    return settings


def get_chat_service(
    uow: Annotated[UnitOfWork, Depends(get_content_uow)],
    id_generator: IDGeneratorDep,
    llm_client: LLMClientDep,
    chat_settings: Annotated[Settings, Depends(get_chat_settings)],
) -> AbstractChatService:
    return ChatService(
        uow=uow,
        id_generator=id_generator,
        llm_client=llm_client,
        settings=chat_settings,
    )


ChatServiceDep = Annotated[
    AbstractChatService,
    Depends(get_chat_service),
]