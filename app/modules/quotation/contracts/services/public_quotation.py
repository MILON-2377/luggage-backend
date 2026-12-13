from abc import abstractmethod

from app.core.contracts.services.service import AbstractService
from app.modules.quotation.dtos.public_quotation import (
    AcceptPublicQuotationCommand,
    AcceptPublicQuotationResult,
    CreatePublicQuotationChangeRequestCommand,
    CreatePublicQuotationChangeRequestResult,
    GetPublicQuotationPDFQuery,
    GetPublicQuotationQuery,
    GetPublicQuotationResult,
    RejectPublicQuotationCommand,
    RejectPublicQuotationResult,
)


class AbstractPublicQuotationService(AbstractService):
    @abstractmethod
    async def get_quotation(
        self,
        query: GetPublicQuotationQuery,
    ) -> GetPublicQuotationResult:
        raise NotImplementedError

    @abstractmethod
    async def get_quotation_pdf(
        self,
        query: GetPublicQuotationPDFQuery,
    ) -> bytes:
        raise NotImplementedError

    @abstractmethod
    async def accept_quotation(
        self,
        command: AcceptPublicQuotationCommand,
    ) -> AcceptPublicQuotationResult:
        raise NotImplementedError

    @abstractmethod
    async def reject_quotation(
        self,
        command: RejectPublicQuotationCommand,
    ) -> RejectPublicQuotationResult:
        raise NotImplementedError

    @abstractmethod
    async def create_change_request(
        self,
        command: CreatePublicQuotationChangeRequestCommand,
    ) -> CreatePublicQuotationChangeRequestResult:
        raise NotImplementedError
