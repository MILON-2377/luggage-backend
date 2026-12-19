import uuid
from abc import abstractmethod

from app.core.contracts.services.service import AbstractService
from app.modules.content.dtos.faq import (
    CreateFaqCommand,
    DeleteFaqCommand,
    FaqCategoriesResult,
    FaqListResult,
    FaqResult,
    ListFaqsQuery,
    PublicFaqListResult,
    RestoreFaqCommand,
    UpdateFaqCommand,
)
from app.modules.content.enums import Language


class AbstractFaqService(AbstractService):
    @abstractmethod
    async def list_faqs(
        self,
        query: ListFaqsQuery,
    ) -> FaqListResult:
        raise NotImplementedError

    @abstractmethod
    async def get_by_id(
        self,
        faq_id: uuid.UUID,
    ) -> FaqResult:
        raise NotImplementedError

    @abstractmethod
    async def create(
        self,
        command: CreateFaqCommand,
    ) -> FaqResult:
        raise NotImplementedError

    @abstractmethod
    async def update(
        self,
        command: UpdateFaqCommand,
    ) -> FaqResult:
        raise NotImplementedError

    @abstractmethod
    async def delete(
        self,
        command: DeleteFaqCommand,
    ) -> None:
        raise NotImplementedError

    @abstractmethod
    async def restore(
        self,
        command: RestoreFaqCommand,
    ) -> FaqResult:
        raise NotImplementedError

    @abstractmethod
    async def list_categories(
        self,
        language: Language | None = None,
    ) -> FaqCategoriesResult:
        raise NotImplementedError

    @abstractmethod
    async def get_public_faqs(
        self,
        language: Language | None = None,
    ) -> PublicFaqListResult:
        raise NotImplementedError