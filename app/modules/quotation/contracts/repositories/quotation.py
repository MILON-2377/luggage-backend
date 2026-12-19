import uuid
from abc import abstractmethod
from datetime import datetime

from app.core.contracts.database.repository import AbstractRepository
from app.modules.inquiry.models.inquiry import Inquiry
from app.modules.quotation.dtos.quotation import (
    QuotationListFilters,
    QuotationSortBy,
    SortOrder,
)
from app.modules.quotation.enums import QuotationStatus
from app.modules.quotation.models.quotation import Quotation
from app.modules.quotation.models.quotation_acceptance import (
    QuotationAcceptance,
)
from app.modules.quotation.models.quotation_access_token import (
    QuotationAccessToken,
)
from app.modules.quotation.models.quotation_activity import QuotationActivity
from app.modules.quotation.models.quotation_change_request import (
    QuotationChangeRequest,
)
from app.modules.quotation.models.quotation_rejection import QuotationRejection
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

    @abstractmethod
    async def get_quotation_stats(
        self,
        now: datetime,
        expiring_before: datetime,
    ) -> tuple[dict[QuotationStatus, int], int]:
        raise NotImplementedError

    @abstractmethod
    async def soft_delete(
        self,
        quotation: Quotation,
        deleted_at: datetime,
    ) -> None:
        raise NotImplementedError

    @abstractmethod
    async def get_by_id_for_update_including_deleted(
        self,
        quotation_id: uuid.UUID,
    ) -> Quotation | None:
        raise NotImplementedError

    @abstractmethod
    async def get_by_inquiry_id(
        self,
        inquiry_id: uuid.UUID,
    ) -> list[Quotation]:
        raise NotImplementedError

    @abstractmethod
    async def get_versions(self, quotation_id: uuid.UUID) -> list[QuotationVersion]:
        raise NotImplementedError

    @abstractmethod
    async def quotation_exists(self, quotation_id: uuid.UUID) -> bool:
        raise NotImplementedError

    @abstractmethod
    async def get_version_by_id(
        self,
        quotation_id: uuid.UUID,
        version_id: uuid.UUID,
    ) -> QuotationVersion | None:
        raise NotImplementedError

    @abstractmethod
    async def extend_access_tokens_expiry(
        self,
        quotation_id: uuid.UUID,
        previous_valid_until: datetime | None,
        new_valid_until: datetime,
        token_ttl_days: int,
    ) -> int:
        raise NotImplementedError

    @abstractmethod
    async def get_access_tokens(
        self,
        quotation_id: uuid.UUID,
    ) -> list[QuotationAccessToken]:
        raise NotImplementedError

    @abstractmethod
    async def revoke_access_token(
        self,
        quotation_id: uuid.UUID,
        token_id: uuid.UUID,
        revoked_at: datetime,
    ) -> bool:
        raise NotImplementedError

    @abstractmethod
    async def get_access_token_with_quotation(
        self,
        token_hash: str,
    ) -> QuotationAccessToken | None:
        raise NotImplementedError

    @abstractmethod
    async def get_access_token_with_quotation_for_update(
        self,
        token_hash: str,
    ) -> QuotationAccessToken | None:
        raise NotImplementedError

    @abstractmethod
    def create_acceptance(
        self,
        acceptance: QuotationAcceptance,
    ) -> None:
        raise NotImplementedError

    @abstractmethod
    def create_rejection(
        self,
        rejection: QuotationRejection,
    ) -> None:
        raise NotImplementedError

    @abstractmethod
    def create_change_request(
        self,
        change_request: QuotationChangeRequest,
    ) -> None:
        raise NotImplementedError

    @abstractmethod
    async def get_change_requests(
        self,
        quotation_id: uuid.UUID,
    ) -> list[QuotationChangeRequest]:
        raise NotImplementedError

    @abstractmethod
    async def get_change_request_for_update(
        self,
        quotation_id: uuid.UUID,
        change_request_id: uuid.UUID,
    ) -> QuotationChangeRequest | None:
        raise NotImplementedError

    @abstractmethod
    async def get_inquiry_for_update(
        self,
        inquiry_id: uuid.UUID,
    ) -> Inquiry | None:
        raise NotImplementedError

    @abstractmethod
    async def draft_exists_for_inquiry(
        self,
        inquiry_id: uuid.UUID,
    ) -> bool:
        raise NotImplementedError


    @abstractmethod
    async def list_expired_sent_for_update(
        self,
        now: datetime,
        limit: int,
    ) -> list[Quotation]:
        raise NotImplementedError
