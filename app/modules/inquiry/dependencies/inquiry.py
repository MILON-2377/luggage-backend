from typing import Annotated

from fastapi import Depends

from app.core.config import Settings
from app.core.database.unit_of_work import UnitOfWork
from app.core.generators.dependencies import IDGeneratorDep
from app.core.storage.dependencies import MediaStorageDep, get_settings
from app.modules.inquiry.dependencies.uow import get_inquiry_uow
from app.modules.inquiry.services.inquiry import InquiryService


def get_inquiry_service(
    uow: Annotated[UnitOfWork, Depends(get_inquiry_uow)],
    id_generator: IDGeneratorDep,
    storage: MediaStorageDep,
    settings: Annotated[Settings, Depends(get_settings)],
) -> InquiryService:
    return InquiryService(
        uow=uow,
        id_generator=id_generator,
        storage=storage,
        settings=settings,
    )


InquiryServiceDep = Annotated[
    InquiryService,
    Depends(get_inquiry_service),
]
