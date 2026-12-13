import uuid
from abc import abstractmethod
from datetime import datetime

from app.core.contracts.services.service import AbstractService
from app.modules.quotation.dtos.quotation import (
    CancelQuotationCommand,
    CancelQuotationResult,
    CreateQuotationAccessTokenCommand,
    CreateQuotationAccessTokenResult,
    CreateQuotationCommand,
    CreateQuotationResult,
    CreateQuotationVersionCommand,
    CreateQuotationVersionResult,
    DeleteQuotationCommand,
    DeleteQuotationResult,
    ExtendQuotationValidityCommand,
    ExtendQuotationValidityResult,
    GetInquiryQuotationsQuery,
    GetInquiryQuotationsResult,
    GetQuotationAccessTokensQuery,
    GetQuotationAccessTokensResult,
    GetQuotationActivitiesQuery,
    GetQuotationActivitiesResult,
    GetQuotationDetailResult,
    GetQuotationVersionQuery,
    GetQuotationVersionResult,
    GetQuotationVersionsQuery,
    GetQuotationVersionsResult,
    QuotationListResult,
    QuotationSortBy,
    QuotationStatsResult,
    RestoreQuotationCommand,
    RestoreQuotationResult,
    RevokeAllQuotationAccessTokensCommand,
    RevokeQuotationAccessTokenCommand,
    SendQuotationCommand,
    SendQuotationResult,
    SortOrder,
    UpdateQuotationCommand,
    UpdateQuotationResult,
    UpdateQuotationVersionCommand,
    UpdateQuotationVersionResult,
)
from app.modules.quotation.enums import QuotationStatus


class AbstractQuotationService(AbstractService):
    @abstractmethod
    async def create(
        self,
        command: CreateQuotationCommand,
    ) -> CreateQuotationResult:
        raise NotImplementedError

    @abstractmethod
    async def get_by_id(
        self,
        quotation_id: uuid.UUID,
    ) -> GetQuotationDetailResult:
        raise NotImplementedError

    @abstractmethod
    async def create_version(
        self,
        command: CreateQuotationVersionCommand,
    ) -> CreateQuotationVersionResult:
        raise NotImplementedError

    @abstractmethod
    async def update_version(
        self,
        command: UpdateQuotationVersionCommand,
    ) -> UpdateQuotationVersionResult:
        raise NotImplementedError

    @abstractmethod
    async def send(
        self,
        command: SendQuotationCommand,
    ) -> SendQuotationResult:
        raise NotImplementedError

    @abstractmethod
    async def list_quotations(
        self,
        page: int,
        page_size: int,
        search: str | None = None,
        status: QuotationStatus | None = None,
        inquiry_id: uuid.UUID | None = None,
        created_from: datetime | None = None,
        created_to: datetime | None = None,
        expiring_within_days: int | None = None,
        include_deleted: bool = False,
        sort_by: QuotationSortBy = "created_at",
        sort_order: SortOrder = "desc",
    ) -> QuotationListResult:
        raise NotImplementedError

    @abstractmethod
    async def get_stats(self) -> QuotationStatsResult:
        raise NotImplementedError

    @abstractmethod
    async def update(
        self,
        command: UpdateQuotationCommand,
    ) -> UpdateQuotationResult:
        raise NotImplementedError

    @abstractmethod
    async def delete(
        self,
        command: DeleteQuotationCommand,
    ) -> DeleteQuotationResult:
        raise NotImplementedError

    @abstractmethod
    async def restore(
        self,
        command: RestoreQuotationCommand,
    ) -> RestoreQuotationResult:
        raise NotImplementedError

    @abstractmethod
    async def get_by_inquiry_id(
        self,
        query: GetInquiryQuotationsQuery,
    ) -> GetInquiryQuotationsResult:
        raise NotImplementedError

    @abstractmethod
    async def get_versions(
        self,
        query: GetQuotationVersionsQuery,
    ) -> GetQuotationVersionsResult:
        raise NotImplementedError

    @abstractmethod
    async def get_version(
        self,
        query: GetQuotationVersionQuery,
    ) -> GetQuotationVersionResult:
        raise NotImplementedError

    @abstractmethod
    async def extend_validity(
        self,
        command: ExtendQuotationValidityCommand,
    ) -> ExtendQuotationValidityResult:
        raise NotImplementedError

    @abstractmethod
    async def cancel(
        self,
        command: CancelQuotationCommand,
    ) -> CancelQuotationResult:
        raise NotImplementedError

    @abstractmethod
    async def get_version_pdf(
        self,
        query: GetQuotationVersionQuery,
    ) -> bytes:
        raise NotImplementedError

    @abstractmethod
    async def get_access_tokens(
        self,
        query: GetQuotationAccessTokensQuery,
    ) -> GetQuotationAccessTokensResult:
        raise NotImplementedError

    @abstractmethod
    async def create_access_token(
        self,
        command: CreateQuotationAccessTokenCommand,
    ) -> CreateQuotationAccessTokenResult:
        raise NotImplementedError

    @abstractmethod
    async def revoke_access_token(
        self,
        command: RevokeQuotationAccessTokenCommand,
    ) -> None:
        raise NotImplementedError

    @abstractmethod
    async def revoke_all_access_tokens(
        self,
        command: RevokeAllQuotationAccessTokensCommand,
    ) -> None:
        raise NotImplementedError


    @abstractmethod
    async def get_activities(
        self,
        query: GetQuotationActivitiesQuery,
    ) -> GetQuotationActivitiesResult:
        raise NotImplementedError
