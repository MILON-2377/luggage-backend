import uuid
from abc import abstractmethod
from dataclasses import dataclass

from app.core.contracts.database.repository import AbstractRepository
from app.modules.inquiry.dtos.inquiry import ListInquiriesQuery
from app.modules.inquiry.enums import InquiryStatus
from app.modules.inquiry.models.inquiry import Inquiry
from app.modules.inquiry.models.inquiry_attachment import InquiryAttachment


@dataclass(frozen=True, slots=True)
class InquiryListRow:
    inquiry: Inquiry
    item_count: int
    attachment_count: int


class AbstractInquiryRepository(AbstractRepository):

    @abstractmethod
    async def get_attachment(
        self,
        inquiry_id: uuid.UUID,
        attachment_id: uuid.UUID,
    ) -> InquiryAttachment | None:
        raise NotImplementedError
    
    @abstractmethod
    async def get_admin_page(
        self,
        query: ListInquiriesQuery,
    ) -> tuple[list[InquiryListRow], int]:
        raise NotImplementedError

    @abstractmethod
    async def get_admin_detail(
        self,
        inquiry_id: uuid.UUID,
    ) -> Inquiry | None:
        raise NotImplementedError

    @abstractmethod
    async def get_by_id_for_update(
        self,
        inquiry_id: uuid.UUID,
    ) -> Inquiry | None:
        raise NotImplementedError

    @abstractmethod
    async def get_by_id_for_update_including_deleted(
        self,
        inquiry_id: uuid.UUID,
    ) -> Inquiry | None:
        raise NotImplementedError

    @abstractmethod
    async def get_status_counts(self) -> dict[InquiryStatus, int]:
        raise NotImplementedError

    @abstractmethod
    def create(self, inquiry: Inquiry) -> None:
        raise NotImplementedError

    @abstractmethod
    async def inquiry_number_exists(
        self,
        inquiry_number: str,
    ) -> bool:
        raise NotImplementedError
