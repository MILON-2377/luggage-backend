import uuid
from abc import abstractmethod

from app.core.contracts.database.repository import AbstractRepository
from app.modules.content.dtos.faq import ListFaqsQuery
from app.modules.content.enums import Language
from app.modules.content.models.faq import FAQ


class AbstractFaqRepository(AbstractRepository):
    @abstractmethod
    def create(self, faq: FAQ) -> None:
        raise NotImplementedError

    @abstractmethod
    async def get_by_id(
        self,
        faq_id: uuid.UUID,
    ) -> FAQ | None:
        raise NotImplementedError

    @abstractmethod
    async def get_by_id_for_update(
        self,
        faq_id: uuid.UUID,
    ) -> FAQ | None:
        raise NotImplementedError

    @abstractmethod
    async def get_by_id_for_update_including_deleted(
        self,
        faq_id: uuid.UUID,
    ) -> FAQ | None:
        raise NotImplementedError

    @abstractmethod
    async def get_admin_page(
        self,
        query: ListFaqsQuery,
    ) -> tuple[list[FAQ], int]:
        raise NotImplementedError

    @abstractmethod
    async def list_published(
        self,
        language: Language | None = None,
    ) -> list[FAQ]:
        raise NotImplementedError

    @abstractmethod
    async def list_categories(
        self,
        language: Language | None = None,
    ) -> list[str]:
        raise NotImplementedError