import uuid
from abc import abstractmethod
from datetime import datetime

from app.core.contracts.services.service import AbstractService
from app.modules.quotation.dtos.quotation import (
    CreateQuotationCommand,
    CreateQuotationResult,
    CreateQuotationVersionCommand,
    CreateQuotationVersionResult,
    GetQuotationDetailResult,
    QuotationListResult,
    QuotationSortBy,
    SendQuotationCommand,
    SendQuotationResult,
    SortOrder,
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
