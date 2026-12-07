from typing import Annotated

from fastapi import Depends

from app.core.config import settings
from app.core.database.unit_of_work import UnitOfWork
from app.core.generators.dependencies import IDGeneratorDep
from app.integrations.security.sha256_token_hasher import SHA256TokenHasher
from app.modules.notification.dependencies.email_outbox import (
    get_email_outbox_service,
)
from app.modules.notification.dependencies.email_renderer import (
    get_email_renderer,
)
from app.modules.notification.services.email_outbox import EmailOutboxService
from app.modules.quotation.dependencies.uow import get_quotation_uow
from app.modules.quotation.services.quotation import QuotationService


def get_quotation_service(
    uow: Annotated[UnitOfWork, Depends(get_quotation_uow)],
    id_generator: IDGeneratorDep,
    email_outbox_service: Annotated[
        EmailOutboxService,
        Depends(get_email_outbox_service),
    ],
) -> QuotationService:
    return QuotationService(
        uow=uow,
        id_generator=id_generator,
        email_outbox_service=email_outbox_service,
        email_renderer=get_email_renderer(),
        token_hasher=SHA256TokenHasher(),
        settings=settings,
    )


QuotationServiceDep = Annotated[
    QuotationService,
    Depends(get_quotation_service),
]
