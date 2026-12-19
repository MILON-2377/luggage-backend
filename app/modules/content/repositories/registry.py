from app.core.contracts.database.unit_of_work import AbstractUnitOfWork
from app.modules.content.contracts.repositories.chat import AbstractChatRepository
from app.modules.content.contracts.repositories.faq import AbstractFaqRepository
from app.modules.content.contracts.repositories.product_knowledge import (
    AbstractProductKnowledgeRepository,
)
from app.modules.content.repositories.chat import ChatRepository
from app.modules.content.repositories.faq import FaqRepository
from app.modules.content.repositories.product_knowledge import (
    ProductKnowledgeRepository,
)


def register_content_repositories(
    uow: AbstractUnitOfWork,
) -> None:
    if not uow.has_repository(AbstractProductKnowledgeRepository):
        uow.register_repository(
            AbstractProductKnowledgeRepository,
            ProductKnowledgeRepository(uow.session),
        )

    if not uow.has_repository(AbstractFaqRepository):
        uow.register_repository(
            AbstractFaqRepository,
            FaqRepository(uow.session),
        )

    if not uow.has_repository(AbstractChatRepository):
        uow.register_repository(
            AbstractChatRepository,
            ChatRepository(uow.session),
        )
