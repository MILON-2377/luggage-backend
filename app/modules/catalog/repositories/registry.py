from app.core.contracts.database.unit_of_work import AbstractUnitOfWork
from app.modules.catalog.contracts.repositories import (
    AbstractCategoryAttributeRepository,
    AbstractCategoryMediaRepository,
    AbstractProductAttributeRepository,
    AbstractProductCategoryRepository,
)
from app.modules.catalog.contracts.repositories.product import (
    AbstractProductRepository,
)
from app.modules.catalog.contracts.repositories.product_attribute_option import (
    AbstractProductAttributeOptionRepository,
)
from app.modules.catalog.contracts.repositories.product_attribute_value import (
    AbstractProductAttributeValueRepository,
)
from app.modules.catalog.contracts.repositories.product_attribute_value_option import (
    AbstractProductAttributeValueOptionRepository,
)
from app.modules.catalog.contracts.repositories.product_media import (
    AbstractProductMediaRepository,
)
from app.modules.catalog.contracts.repositories.product_variant import (
    AbstractProductVariantRepository,
)
from app.modules.catalog.repositories.category_attribute import (
    CategoryAttributeRepository,
)
from app.modules.catalog.repositories.category_media import (
    CategoryMediaRepository,
)
from app.modules.catalog.repositories.product import ProductRepository
from app.modules.catalog.repositories.product_attribute import (
    ProductAttributeRepository,
)
from app.modules.catalog.repositories.product_attribute_option import (
    ProductAttributeOptionRepository,
)
from app.modules.catalog.repositories.product_attribute_value import (
    ProductAttributeValueRepository,
)
from app.modules.catalog.repositories.product_attribute_value_option import (
    ProductAttributeValueOptionRepository,
)
from app.modules.catalog.repositories.product_category import (
    ProductCategoryRepository,
)
from app.modules.catalog.repositories.product_media import ProductMediaRepository
from app.modules.catalog.repositories.product_variant import ProductVariantRepository
from app.modules.media.contracts.repositories.media_asset import (
    AbstractMediaAssetRepository,
)
from app.modules.media.repositories.media_asset import MediaAssetRepository


def register_catalog_repositories(
    uow: AbstractUnitOfWork,
) -> None:
    session = uow.session

    repositories = (
        (AbstractProductCategoryRepository, ProductCategoryRepository),
        (AbstractCategoryAttributeRepository, CategoryAttributeRepository),
        (AbstractCategoryMediaRepository, CategoryMediaRepository),
        (AbstractProductAttributeRepository, ProductAttributeRepository),
        (AbstractMediaAssetRepository, MediaAssetRepository),
        (AbstractProductRepository, ProductRepository),
        (
            AbstractProductAttributeOptionRepository,
            ProductAttributeOptionRepository,
        ),
        (
            AbstractProductAttributeValueRepository,
            ProductAttributeValueRepository,
        ),
        (
            AbstractProductAttributeValueOptionRepository,
            ProductAttributeValueOptionRepository,
        ),
        (AbstractProductMediaRepository, ProductMediaRepository),
        (AbstractProductVariantRepository, ProductVariantRepository),
    )

    for contract, implementation in repositories:
        if not uow.has_repository(contract):
            uow.register_repository(
                contract,
                implementation(session),
            )
