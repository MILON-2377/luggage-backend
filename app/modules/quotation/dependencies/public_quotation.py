from typing import Annotated

from fastapi import Depends

from app.core.database.unit_of_work import UnitOfWork
from app.core.generators.dependencies import IDGeneratorDep
from app.integrations.security.sha256_token_hasher import SHA256TokenHasher
from app.modules.quotation.dependencies.uow import get_quotation_uow
from app.modules.quotation.services.public_quotation import (
    PublicQuotationService,
)


def get_public_quotation_service(
    uow: Annotated[UnitOfWork, Depends(get_quotation_uow)],
    id_generator: IDGeneratorDep,
) -> PublicQuotationService:
    return PublicQuotationService(
        uow=uow,
        token_hasher=SHA256TokenHasher(),
        id_generator=id_generator,
    )


PublicQuotationServiceDep = Annotated[
    PublicQuotationService,
    Depends(get_public_quotation_service),
]