import uuid
from abc import abstractmethod
from datetime import datetime

from app.core.contracts.database.repository import AbstractRepository
from app.modules.quotation.dtos.quotation import (
    QuotationListFilters,
    QuotationSortBy,
    SortOrder,
)
from app.modules.quotation.models.quotation import Quotation
from app.modules.quotation.models.quotation_access_token import (
    QuotationAccessToken,
)
from app.modules.quotation.models.quotation_activity import QuotationActivity
from app.modules.quotation.models.quotation_version import QuotationVersion


class AbstractQuotationRepository(AbstractRepository):
    @abstractmethod
    def create(self, quotation: Quotation) -> None:
        raise NotImplementedError

    @abstractmethod
    async def get_next_quotation_sequence(self) -> int:
        raise NotImplementedError

    @abstractmethod
    async def inquiry_exists(self, inquiry_id: uuid.UUID) -> bool:
        raise NotImplementedError

    @abstractmethod
    async def get_by_id_with_details(
        self,
        quotation_id: uuid.UUID,
    ) -> Quotation | None:
        raise NotImplementedError

    @abstractmethod
    async def get_by_id_for_update(
        self,
        quotation_id: uuid.UUID,
    ) -> Quotation | None:
        raise NotImplementedError

    @abstractmethod
    async def get_next_version_number(
        self,
        quotation_id: uuid.UUID,
    ) -> int:
        raise NotImplementedError

    @abstractmethod
    def create_version(self, version: QuotationVersion) -> None:
        raise NotImplementedError

    @abstractmethod
    async def get_current_version_for_update(
        self,
        quotation_id: uuid.UUID,
    ) -> QuotationVersion | None:
        raise NotImplementedError

    @abstractmethod
    def create_access_token(
        self,
        access_token: QuotationAccessToken,
    ) -> None:
        raise NotImplementedError

    @abstractmethod
    def create_activity(
        self,
        activity: QuotationActivity,
    ) -> None:
        raise NotImplementedError

    @abstractmethod
    async def revoke_active_access_tokens(
        self,
        quotation_id: uuid.UUID,
        revoked_at: datetime,
    ) -> int:
        raise NotImplementedError

    @abstractmethod
    async def get_quotation_page(
        self,
        offset: int,
        limit: int,
        filters: QuotationListFilters,
        sort_by: QuotationSortBy,
        sort_order: SortOrder,
    ) -> tuple[list[Quotation], int]:
        raise NotImplementedError
