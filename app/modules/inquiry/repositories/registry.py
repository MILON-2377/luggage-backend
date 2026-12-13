from app.core.contracts.database.unit_of_work import AbstractUnitOfWork
from app.modules.inquiry.contracts.repositories.inquiry import (
    AbstractInquiryRepository,
)
from app.modules.inquiry.repositories.inquiry import InquiryRepository


def register_inquiry_repositories(
    uow: AbstractUnitOfWork,
) -> None:
    if not uow.has_repository(AbstractInquiryRepository):
        uow.register_repository(
            AbstractInquiryRepository,
            InquiryRepository(uow.session),
        )