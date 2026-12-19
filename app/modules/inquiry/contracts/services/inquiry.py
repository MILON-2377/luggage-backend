import uuid
from abc import abstractmethod

from app.core.contracts.services.service import AbstractService
from app.modules.inquiry.dtos.inquiry import (
    AssignInquiryCommand,
    InquiryAttachmentDownloadResult,
    InquiryDetailResult,
    InquiryListResult,
    InquirySummaryResult,
    ListInquiriesQuery,
    UpdateInquiryStatusCommand,
)
from app.modules.inquiry.dtos.public_inquiry import (
    CreatePublicInquiryCommand,
    CreatePublicInquiryResult,
)


class AbstractInquiryService(AbstractService):
    @abstractmethod
    async def get_attachment_download(
        self,
        inquiry_id: uuid.UUID,
        attachment_id: uuid.UUID,
    ) -> InquiryAttachmentDownloadResult:
        raise NotImplementedError

    @abstractmethod
    async def list_inquiries(
        self,
        query: ListInquiriesQuery,
    ) -> InquiryListResult:
        raise NotImplementedError

    @abstractmethod
    async def get_by_id(
        self,
        inquiry_id: uuid.UUID,
    ) -> InquiryDetailResult:
        raise NotImplementedError

    @abstractmethod
    async def update_status(
        self,
        command: UpdateInquiryStatusCommand,
    ) -> InquiryDetailResult:
        raise NotImplementedError

    @abstractmethod
    async def assign(
        self,
        command: AssignInquiryCommand,
    ) -> InquiryDetailResult:
        raise NotImplementedError

    @abstractmethod
    async def delete(
        self,
        inquiry_id: uuid.UUID,
    ) -> None:
        raise NotImplementedError

    @abstractmethod
    async def restore(
        self,
        inquiry_id: uuid.UUID,
    ) -> InquiryDetailResult:
        raise NotImplementedError

    @abstractmethod
    async def get_summary(self) -> InquirySummaryResult:
        raise NotImplementedError

    @abstractmethod
    async def create_public_inquiry(
        self,
        command: CreatePublicInquiryCommand,
    ) -> CreatePublicInquiryResult:
        raise NotImplementedError
