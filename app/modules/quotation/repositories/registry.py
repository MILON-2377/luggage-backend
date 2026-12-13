from app.core.contracts.database.unit_of_work import AbstractUnitOfWork
from app.modules.quotation.contracts.repositories.quotation import (
    AbstractQuotationRepository,
)
from app.modules.quotation.repositories.quotation import QuotationRepository


def register_quotation_repositories(
    uow: AbstractUnitOfWork,
) -> None:
    if not uow.has_repository(AbstractQuotationRepository):
        uow.register_repository(
            AbstractQuotationRepository,
            QuotationRepository(uow.session),
        )