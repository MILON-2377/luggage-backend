from typing import Annotated

from fastapi import Depends

from app.core.database.unit_of_work import UnitOfWork
from app.core.generators.dependencies import IDGeneratorDep
from app.modules.content.contracts.services.faq import AbstractFaqService
from app.modules.content.dependencies.uow import get_content_uow
from app.modules.content.services.faq import FaqService


def get_faq_service(
    uow: Annotated[UnitOfWork, Depends(get_content_uow)],
    id_generator: IDGeneratorDep,
) -> AbstractFaqService:
    return FaqService(
        uow=uow,
        id_generator=id_generator,
    )


FaqServiceDep = Annotated[
    AbstractFaqService,
    Depends(get_faq_service),
]