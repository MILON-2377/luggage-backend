from typing import Annotated

from fastapi import Depends

from app.core.database.unit_of_work import UnitOfWork
from app.core.generators.dependencies import IDGeneratorDep, SlugGeneratorDep
from app.modules.catalog.dependencies.uow import get_catalog_uow
from app.modules.catalog.services.product import ProductService


def get_product_service(
    uow: Annotated[UnitOfWork, Depends(get_catalog_uow)],
    id_generator: IDGeneratorDep,
    slug_generator: SlugGeneratorDep,
) -> ProductService:
    return ProductService(
        uow=uow,
        id_generator=id_generator,
        slug_generator=slug_generator,
    )


ProductServiceDep = Annotated[
    ProductService,
    Depends(get_product_service),
]