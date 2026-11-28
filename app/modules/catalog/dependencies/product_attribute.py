from typing import Annotated

from fastapi import Depends

from app.core.database.unit_of_work import UnitOfWork
from app.core.generators.dependencies import IDGeneratorDep, SlugGeneratorDep
from app.modules.catalog.dependencies.uow import get_catalog_uow
from app.modules.catalog.services.product_attribute import ProductAttributeService


def get_product_attribute_service(
    uow: Annotated[UnitOfWork, Depends(get_catalog_uow)],
    id_generator: IDGeneratorDep,
    slug_generator: SlugGeneratorDep,
) -> ProductAttributeService:
    return ProductAttributeService(
        uow=uow,
        id_generator=id_generator,
        slug_generator=slug_generator,
    )


ProductAttributeServiceDep = Annotated[
    ProductAttributeService,
    Depends(get_product_attribute_service),
]
