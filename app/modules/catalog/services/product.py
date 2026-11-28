import uuid
from collections import Counter
from collections.abc import Iterable
from typing import TypeVar

from app.core.contracts.database.unit_of_work import AbstractUnitOfWork
from app.core.contracts.generators.id_generator import AbstractIDGenerator
from app.core.contracts.generators.slug_generator import AbstractSlugGenerator
from app.core.enums.record_status import RecordStatus
from app.modules.catalog.contracts.repositories.product import (
    AbstractProductRepository,
)
from app.modules.catalog.contracts.repositories.product_attribute_option import (
    AbstractProductAttributeOptionRepository,
)
from app.modules.catalog.contracts.repositories.product_category import (
    AbstractProductCategoryRepository,
)
from app.modules.catalog.contracts.services.product import AbstractProductService
from app.modules.catalog.dtos.product import (
    CreateProductCommand,
    CreateProductResult,
)
from app.modules.catalog.errors.product import (
    ProductCodeAlreadyExistsError,
    ProductDuplicateAttributeValueError,
    ProductDuplicateMediaAssetError,
    ProductDuplicateVariantSkuError,
    ProductInvalidAttributeOptionError,
    ProductInvalidCategoryAttributeError,
    ProductMediaAssetNotFoundError,
    ProductMediaAssetNotReadyError,
    ProductMissingRequiredAttributeError,
    ProductSlugAlreadyExistsError,
    ProductVariantSkuAlreadyExistsError,
)
from app.modules.catalog.errors.product_category import (
    ProductCategoryNotFoundError,
)
from app.modules.catalog.models.product import Product
from app.modules.catalog.models.product_attribute_value import ProductAttributeValue
from app.modules.catalog.models.product_attribute_value_option import (
    ProductAttributeValueOption,
)
from app.modules.catalog.models.product_media import ProductMedia
from app.modules.catalog.models.product_variant import ProductVariant
from app.modules.media.contracts.repositories.media_asset import (
    AbstractMediaAssetRepository,
)
from app.modules.media.enums import MediaStatus

T = TypeVar("T")

SLUG_SUFFIX_LENGTH = 6
SLUG_MAX_SUFFIX_ATTEMPTS = 5


def _first_duplicate(values: Iterable[T]) -> T | None:
    for value, count in Counter(values).items():
        if count > 1:
            return value
    return None


class ProductService(AbstractProductService):
    def __init__(
        self,
        uow: AbstractUnitOfWork,
        id_generator: AbstractIDGenerator,
        slug_generator: AbstractSlugGenerator,
    ) -> None:
        self.uow = uow
        self.id_generator = id_generator
        self.slug_generator = slug_generator

    async def _generate_unique_slug(
        self,
        product_repository: AbstractProductRepository,
        name: str,
    ) -> str:
        base_slug = self.slug_generator.generate(name)

        if await product_repository.get_by_slug(base_slug) is None:
            return base_slug

        for _ in range(SLUG_MAX_SUFFIX_ATTEMPTS):
            candidate = self.slug_generator.generate(
                name,
                random_suffix_length=SLUG_SUFFIX_LENGTH,
            )
            if await product_repository.get_by_slug(candidate) is None:
                return candidate

        raise ProductSlugAlreadyExistsError(base_slug)

    async def create(
        self,
        payload: CreateProductCommand,
        *,
        created_by: uuid.UUID | None = None,
    ) -> CreateProductResult:
        product_repository = self.uow.get_repository(
            AbstractProductRepository,
        )
        category_repository = self.uow.get_repository(
            AbstractProductCategoryRepository,
        )
        attribute_option_repository = self.uow.get_repository(
            AbstractProductAttributeOptionRepository,
        )
        media_asset_repository = self.uow.get_repository(
            AbstractMediaAssetRepository,
        )

        category = await category_repository.get_by_id_with_category_attributes(
            payload.category_id,
        )
        if category is None:
            raise ProductCategoryNotFoundError()

        if await product_repository.get_by_product_code(payload.product_code):
            raise ProductCodeAlreadyExistsError(payload.product_code)

        slug = await self._generate_unique_slug(product_repository, payload.name)

        variant_skus = [item.sku.strip().lower() for item in payload.variants]

        duplicate_sku = _first_duplicate(variant_skus)
        if duplicate_sku is not None:
            raise ProductDuplicateVariantSkuError(duplicate_sku)

        if variant_skus:
            existing_variants = await product_repository.get_variants_by_skus(
                variant_skus,
            )
            if existing_variants:
                existing_skus = {
                    variant.sku.strip().lower() for variant in existing_variants
                }
                conflicting_sku = next(
                    item.sku
                    for item in payload.variants
                    if item.sku.strip().lower() in existing_skus
                )
                raise ProductVariantSkuAlreadyExistsError(conflicting_sku)

        attribute_ids = [
            item.attribute_id
            for item in payload.attribute_values
            if item.attribute_id is not None
        ]

        duplicate_attribute_id = _first_duplicate(attribute_ids)
        if duplicate_attribute_id is not None:
            raise ProductDuplicateAttributeValueError(duplicate_attribute_id)

        category_attributes = {
            item.attribute_id: item for item in category.category_attributes
        }

        for attribute_id in attribute_ids:
            if attribute_id not in category_attributes:
                raise ProductInvalidCategoryAttributeError(attribute_id)

        provided_attribute_ids = set(attribute_ids)
        for category_attribute in category.category_attributes:
            if (
                category_attribute.is_required
                and category_attribute.attribute_id not in provided_attribute_ids
            ):
                raise ProductMissingRequiredAttributeError(
                    category_attribute.attribute_id,
                )

        option_ids: list[uuid.UUID] = []
        for item in payload.attribute_values:
            if item.is_custom:
                continue

            if item.attribute_id is None:
                raise ProductInvalidCategoryAttributeError(payload.category_id)

            selected_option_ids = [
                selected.option_id for selected in item.selected_options
            ]

            duplicate_selected_id = _first_duplicate(selected_option_ids)
            if duplicate_selected_id is not None:
                raise ProductInvalidAttributeOptionError(
                    attribute_id=item.attribute_id,
                    option_id=duplicate_selected_id,
                )

            if item.option_id is not None:
                option_ids.append(item.option_id)
            option_ids.extend(selected_option_ids)

        if option_ids:
            options = await attribute_option_repository.get_by_ids(
                list(dict.fromkeys(option_ids)),
            )
            options_by_id = {option.id: option for option in options}

            for item in payload.attribute_values:
                if item.is_custom:
                    continue

                requested_option_ids = [
                    selected.option_id for selected in item.selected_options
                ]
                if item.option_id is not None:
                    requested_option_ids.append(item.option_id)

                for option_id in requested_option_ids:
                    option = options_by_id.get(option_id)
                    if option is None or option.attribute_id != item.attribute_id:
                        raise ProductInvalidAttributeOptionError(
                            attribute_id=item.attribute_id,
                            option_id=option_id,
                        )

        media_asset_ids = [item.media_asset_id for item in payload.media]

        duplicate_media_id = _first_duplicate(media_asset_ids)
        if duplicate_media_id is not None:
            raise ProductDuplicateMediaAssetError(duplicate_media_id)

        if media_asset_ids:
            media_assets = await media_asset_repository.get_by_ids(media_asset_ids)
            media_assets_by_id = {asset.id: asset for asset in media_assets}

            for media_asset_id in media_asset_ids:
                media_asset = media_assets_by_id.get(media_asset_id)
                if media_asset is None:
                    raise ProductMediaAssetNotFoundError(str(media_asset_id))
                if media_asset.status != MediaStatus.READY:
                    raise ProductMediaAssetNotReadyError(str(media_asset_id))

        attribute_values = [
            ProductAttributeValue(
                id=self.id_generator.generate(),
                attribute_id=item.attribute_id,
                value=item.value,
                is_custom=item.is_custom,
                custom_attribute_name=item.custom_attribute_name,
                custom_attribute_unit=item.custom_attribute_unit,
                display_order=item.display_order,
                option_id=None if item.is_custom else item.option_id,
                selected_options=(
                    []
                    if item.is_custom
                    else [
                        ProductAttributeValueOption(
                            id=self.id_generator.generate(),
                            option_id=selected.option_id,
                        )
                        for selected in item.selected_options
                    ]
                ),
            )
            for item in payload.attribute_values
        ]

        variants = [
            ProductVariant(
                id=self.id_generator.generate(),
                sku=item.sku.strip(),
                name=item.name,
                variant_type=item.variant_type,
                variant_value=item.variant_value,
                additional_price=item.additional_price,
                currency=item.currency,
                display_order=item.display_order,
                status=item.status,
            )
            for item in payload.variants
        ]

        media = [
            ProductMedia(
                id=self.id_generator.generate(),
                media_asset_id=item.media_asset_id,
                media_role=item.media_role,
                display_order=item.display_order,
            )
            for item in payload.media
        ]

        product = Product(
            id=self.id_generator.generate(),
            category_id=payload.category_id,
            product_code=payload.product_code,
            name=payload.name,
            slug=slug,
            short_description=payload.short_description,
            description=payload.description,
            starting_price=payload.starting_price,
            currency=payload.currency,
            minimum_order_quantity=payload.minimum_order_quantity,
            is_featured=payload.is_featured,
            display_order=payload.display_order,
            created_by=created_by,
            status=RecordStatus.DRAFT,
            attribute_values=attribute_values,
            variants=variants,
            media=media,
        )

        product_repository.create(product)

        await self.uow.flush()

        return CreateProductResult(
            product_id=product.id,
            category_id=product.category_id,
            product_code=product.product_code,
            name=product.name,
            slug=product.slug,
            status=product.status,
        )