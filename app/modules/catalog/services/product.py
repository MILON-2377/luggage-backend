import re
import uuid
from collections import Counter
from collections.abc import Awaitable, Callable, Iterable
from datetime import UTC, datetime
from math import ceil
from typing import TypeVar

from sqlalchemy.exc import IntegrityError

from app.core.contracts.database.unit_of_work import AbstractUnitOfWork
from app.core.contracts.generators.id_generator import AbstractIDGenerator
from app.core.contracts.generators.slug_generator import AbstractSlugGenerator
from app.core.enums.record_status import RecordStatus
from app.core.errors.base import AppError
from app.core.pagination.cursor import (
    CursorPayload,
    build_filter_hash,
    decode_cursor,
    encode_cursor,
)
from app.core.unset import UNSET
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
    CreateProductAttributeValueCommand,
    CreateProductCommand,
    CreateProductResult,
    ListProductsQuery,
    ListProductsResult,
    ListPublicProductsQuery,
    ListPublicProductsResult,
    ProductCategorySummary,
    ProductDetailAttributeValueItem,
    ProductDetailMediaItem,
    ProductDetailOptionItem,
    ProductDetailResult,
    ProductDetailVariantItem,
    ProductLifecycleCommand,
    ProductLifecycleItemResult,
    ProductListCategory,
    ProductListImage,
    ProductListItem,
    PublicProductDetailAttributeValue,
    PublicProductDetailMedia,
    PublicProductDetailOption,
    PublicProductDetailResult,
    PublicProductDetailVariant,
    PublicProductListCategory,
    PublicProductListImage,
    PublicProductListItem,
    UpdateProductAttributeValueCommand,
    UpdateProductCommand,
    UpdateProductMediaCommand,
    UpdateProductResult,
    UpdateProductVariantCommand,
)
from app.modules.catalog.enums import (
    AttributeDataType,
    ProductCategoryStatus,
    ProductMediaRole,
    PublicProductSort,
)
from app.modules.catalog.errors.product import (
    ProductAttributeValueImmutableError,
    ProductAttributeValueNotFoundError,
    ProductCategoryNotActiveError,
    ProductCodeAlreadyExistsError,
    ProductDuplicateAttributeValueError,
    ProductDuplicateAttributeValueIdError,
    ProductDuplicateCustomAttributeNameError,
    ProductDuplicateMediaAssetError,
    ProductDuplicateMediaIdError,
    ProductDuplicateVariantIdError,
    ProductDuplicateVariantOptionError,
    ProductDuplicateVariantSkuError,
    ProductInvalidAttributeOptionError,
    ProductInvalidAttributeOptionUsageError,
    ProductInvalidCategoryAttributeError,
    ProductInvalidStatusTransitionError,
    ProductMediaAssetImmutableError,
    ProductMediaAssetNotFoundError,
    ProductMediaAssetNotReadyError,
    ProductMediaNotFoundError,
    ProductMissingRequiredAttributeError,
    ProductMultiplePrimaryMediaError,
    ProductNotFoundError,
    ProductPriceCurrencyMismatchError,
    ProductPrimaryMediaRequiredError,
    ProductSlugAlreadyExistsError,
    ProductVariantNotFoundError,
    ProductVariantSkuAlreadyExistsError,
    PublicProductInvalidPriceRangeError,
    PublicProductPriceCurrencyRequiredError,
)
from app.modules.catalog.errors.product_category import (
    ProductCategoryNotFoundError,
)
from app.modules.catalog.models.category_attribute import CategoryAttribute
from app.modules.catalog.models.product import Product
from app.modules.catalog.models.product_attribute_value import ProductAttributeValue
from app.modules.catalog.models.product_attribute_value_option import (
    ProductAttributeValueOption,
)
from app.modules.catalog.models.product_media import ProductMedia
from app.modules.catalog.models.product_variant import ProductVariant
from app.modules.catalog.repositories.public_product_sort import (
    PUBLIC_PRODUCT_SORTS,
)
from app.modules.catalog.services.product_image import (
    resolve_media_url,
    resolve_primary_image_url,
)
from app.modules.media.contracts.repositories.media_asset import (
    AbstractMediaAssetRepository,
)
from app.modules.media.enums import (
    MediaFileRole,
    MediaStatus,
    StorageLocationStatus,
)

T = TypeVar("T")

SLUG_SUFFIX_LENGTH = 6
SLUG_MAX_SUFFIX_ATTEMPTS = 5
PRIMARY_MEDIA_ROLE = ProductMediaRole("primary")
PRICE_SORTS = frozenset(
    {PublicProductSort.PRICE_ASC, PublicProductSort.PRICE_DESC},
)


def _first_duplicate(values: Iterable[T]) -> T | None:
    for value, count in Counter(values).items():
        if count > 1:
            return value
    return None


def _variant_key(variant_type: str, variant_value: str) -> tuple[str, str]:
    return variant_type.strip().lower(), variant_value.strip().lower()


def _ensure_single_primary(roles: Iterable[ProductMediaRole]) -> None:
    if sum(1 for role in roles if role == PRIMARY_MEDIA_ROLE) > 1:
        raise ProductMultiplePrimaryMediaError()


def _validate_option_usage(
    items: Iterable[
        CreateProductAttributeValueCommand | UpdateProductAttributeValueCommand
    ],
    category_attributes: dict[uuid.UUID, CategoryAttribute],
) -> None:
    for item in items:
        if item.is_custom or item.attribute_id is None:
            continue

        category_attribute = category_attributes.get(item.attribute_id)
        if category_attribute is None:
            continue

        data_type = category_attribute.attribute.data_type
        has_option_id = item.option_id is not None
        selected_count = len(item.selected_options)

        if data_type == AttributeDataType.SELECT:
            if int(has_option_id) + selected_count > 1:
                raise ProductInvalidAttributeOptionUsageError(
                    attribute_id=item.attribute_id,
                    data_type=data_type.value,
                    message="A select attribute accepts at most one option.",
                )
        elif data_type == AttributeDataType.MULTI_SELECT:
            if has_option_id:
                raise ProductInvalidAttributeOptionUsageError(
                    attribute_id=item.attribute_id,
                    data_type=data_type.value,
                    message="A multi_select attribute must use selected_options.",
                )
        elif has_option_id or selected_count:
            raise ProductInvalidAttributeOptionUsageError(
                attribute_id=item.attribute_id,
                data_type=data_type.value,
                message="This attribute type does not accept options.",
            )


_CONFLICT_VALUE_PATTERN = re.compile(r"=\((.*?)\)\s+already exists", re.DOTALL)


def _constraint_name(exc: IntegrityError) -> str:
    orig = exc.orig
    cause = getattr(orig, "__cause__", None)
    diag = getattr(orig, "diag", None)

    return (
        getattr(orig, "constraint_name", None)
        or getattr(cause, "constraint_name", None)
        or getattr(diag, "constraint_name", None)
        or ""
    ).lower()


_UNIQUE_VIOLATION = "23505"

_PRODUCT_CODE_INDEX = "uq_products_product_code_lower_active"
_PRODUCT_SLUG_INDEX = "uq_products_slug_active"
_VARIANT_SKU_INDEX = "uq_product_variants_sku_lower_active"


def _sqlstate(exc: IntegrityError) -> str | None:
    orig = exc.orig
    cause = getattr(orig, "__cause__", None)

    return (
        getattr(orig, "sqlstate", None)
        or getattr(orig, "pgcode", None)
        or getattr(cause, "sqlstate", None)
        or getattr(cause, "pgcode", None)
    )


def _conflict_error(
    exc: IntegrityError,
    *,
    slug: str = "",
    product_code: str = "",
    sku: str = "",
) -> Exception | None:
    if _sqlstate(exc) != _UNIQUE_VIOLATION:
        return None

    name = _constraint_name(exc)
    match = _CONFLICT_VALUE_PATTERN.search(str(exc.orig))
    value = match.group(1) if match else None

    if name == _PRODUCT_SLUG_INDEX:
        return ProductSlugAlreadyExistsError(value or slug)
    if name == _PRODUCT_CODE_INDEX:
        return ProductCodeAlreadyExistsError(value or product_code)
    if name == _VARIANT_SKU_INDEX:
        return ProductVariantSkuAlreadyExistsError(value or sku)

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

    async def create(
        self,
        payload: CreateProductCommand,
        *,
        created_by: uuid.UUID | None = None,
    ) -> CreateProductResult:
        try:
            return await self._create(payload, created_by=created_by)
        except IntegrityError as exc:
            conflict = _conflict_error(
                exc,
                slug=self.slug_generator.generate(payload.name),
                product_code=payload.product_code,
                sku=payload.variants[0].sku if payload.variants else "",
            )
            if conflict is None:
                raise
            raise conflict from exc

    async def update(
        self,
        command: UpdateProductCommand,
        *,
        updated_by: uuid.UUID | None = None,
    ) -> UpdateProductResult:
        try:
            return await self._update(command, updated_by=updated_by)
        except IntegrityError as exc:
            variants = () if command.variants is UNSET else command.variants
            conflict = _conflict_error(
                exc,
                product_code=(
                    "" if command.product_code is UNSET else command.product_code
                ),
                sku=variants[0].sku if variants else "",
            )
            if conflict is None:
                raise
            raise conflict from exc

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

    async def _create(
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

        duplicate_variant_key = _first_duplicate(
            _variant_key(item.variant_type, item.variant_value)
            for item in payload.variants
        )
        if duplicate_variant_key is not None:
            raise ProductDuplicateVariantOptionError(*duplicate_variant_key)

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

        duplicate_custom_name = _first_duplicate(
            item.custom_attribute_name.strip().lower()
            for item in payload.attribute_values
            if item.is_custom and item.custom_attribute_name is not None
        )
        if duplicate_custom_name is not None:
            raise ProductDuplicateCustomAttributeNameError(duplicate_custom_name)

        category_attributes = {
            item.attribute_id: item for item in category.category_attributes
        }

        for attribute_id in attribute_ids:
            if attribute_id not in category_attributes:
                raise ProductInvalidCategoryAttributeError(attribute_id)

        _validate_option_usage(payload.attribute_values, category_attributes)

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

        _ensure_single_primary(item.media_role for item in payload.media)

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

    async def _update(
        self,
        command: UpdateProductCommand,
        *,
        updated_by: uuid.UUID | None = None,
    ) -> UpdateProductResult:
        product_repository = self.uow.get_repository(
            AbstractProductRepository,
        )

        product = await product_repository.get_by_id_for_update(command.product_id)
        if product is None:
            raise ProductNotFoundError(command.product_id)

        if command.product_code is not UNSET:
            existing = await product_repository.get_by_product_code_excluding(
                command.product_code,
                product.id,
            )
            if existing is not None:
                raise ProductCodeAlreadyExistsError(command.product_code)

        final_price = (
            product.starting_price
            if command.starting_price is UNSET
            else command.starting_price
        )
        final_currency = (
            product.currency if command.currency is UNSET else command.currency
        )
        if (final_price is None) != (final_currency is None):
            raise ProductPriceCurrencyMismatchError()

        for field in (
            "product_code",
            "name",
            "short_description",
            "description",
            "starting_price",
            "currency",
            "minimum_order_quantity",
            "is_featured",
            "display_order",
        ):
            value = getattr(command, field)
            if value is not UNSET:
                setattr(product, field, value)

        if command.variants is not UNSET:
            await self._sync_variants(product_repository, product, command.variants)

        if command.attribute_values is not UNSET:
            await self._sync_attribute_values(
                product_repository,
                product,
                command.attribute_values,
            )

        if command.media is not UNSET:
            await self._sync_media(product_repository, product, command.media)

        product.updated_by = updated_by
        product.updated_at = datetime.now(UTC)

        await self.uow.flush()

        return UpdateProductResult(
            product_id=product.id,
            category_id=product.category_id,
            product_code=product.product_code,
            name=product.name,
            slug=product.slug,
            short_description=product.short_description,
            description=product.description,
            starting_price=product.starting_price,
            currency=product.currency,
            minimum_order_quantity=product.minimum_order_quantity,
            is_featured=product.is_featured,
            display_order=product.display_order,
            status=product.status,
        )

    async def _sync_variants(
        self,
        product_repository: AbstractProductRepository,
        product: Product,
        items: tuple[UpdateProductVariantCommand, ...],
    ) -> None:
        existing = await product_repository.get_active_variants(product.id)
        existing_by_id = {variant.id: variant for variant in existing}

        item_ids = [item.id for item in items if item.id is not None]

        duplicate_id = _first_duplicate(item_ids)
        if duplicate_id is not None:
            raise ProductDuplicateVariantIdError(duplicate_id)

        for variant_id in item_ids:
            if variant_id not in existing_by_id:
                raise ProductVariantNotFoundError(variant_id)

        skus = [item.sku.strip().lower() for item in items]

        duplicate_sku = _first_duplicate(skus)
        if duplicate_sku is not None:
            raise ProductDuplicateVariantSkuError(duplicate_sku)

        duplicate_key = _first_duplicate(
            _variant_key(item.variant_type, item.variant_value) for item in items
        )
        if duplicate_key is not None:
            raise ProductDuplicateVariantOptionError(*duplicate_key)

        if skus:
            for found in await product_repository.get_variants_by_skus(skus):
                if found.product_id != product.id:
                    raise ProductVariantSkuAlreadyExistsError(found.sku)

        kept_ids = set(item_ids)
        removed = [variant for variant in existing if variant.id not in kept_ids]
        if removed:
            now = datetime.now(UTC)
            for variant in removed:
                variant.deleted_at = now
            await self.uow.flush()

        updates = [
            (existing_by_id[item.id], item) for item in items if item.id is not None
        ]

        changed = [
            variant
            for variant, item in updates
            if variant.sku.strip().lower() != item.sku.strip().lower()
            or _variant_key(variant.variant_type, variant.variant_value)
            != _variant_key(item.variant_type, item.variant_value)
        ]
        if changed:
            for variant in changed:
                token = uuid.uuid4().hex
                variant.sku = f"tmp-{token}"
                variant.variant_value = f"tmp-{token}"
            await self.uow.flush()

        for variant, item in updates:
            variant.sku = item.sku.strip()
            variant.name = item.name
            variant.variant_type = item.variant_type
            variant.variant_value = item.variant_value
            variant.additional_price = item.additional_price
            variant.currency = item.currency
            variant.display_order = item.display_order
            variant.status = item.status
        if updates:
            await self.uow.flush()

        for item in items:
            if item.id is None:
                product_repository.add_variant(
                    ProductVariant(
                        id=self.id_generator.generate(),
                        product_id=product.id,
                        sku=item.sku.strip(),
                        name=item.name,
                        variant_type=item.variant_type,
                        variant_value=item.variant_value,
                        additional_price=item.additional_price,
                        currency=item.currency,
                        display_order=item.display_order,
                        status=item.status,
                    )
                )
        await self.uow.flush()

    async def _sync_attribute_values(
        self,
        product_repository: AbstractProductRepository,
        product: Product,
        items: tuple[UpdateProductAttributeValueCommand, ...],
    ) -> None:
        category_repository = self.uow.get_repository(
            AbstractProductCategoryRepository,
        )
        attribute_option_repository = self.uow.get_repository(
            AbstractProductAttributeOptionRepository,
        )

        existing = await product_repository.get_attribute_values(product.id)
        existing_by_id = {value.id: value for value in existing}

        item_ids = [item.id for item in items if item.id is not None]

        duplicate_id = _first_duplicate(item_ids)
        if duplicate_id is not None:
            raise ProductDuplicateAttributeValueIdError(duplicate_id)

        for value_id in item_ids:
            if value_id not in existing_by_id:
                raise ProductAttributeValueNotFoundError(value_id)

        for item in items:
            if item.id is None:
                continue
            stored = existing_by_id[item.id]
            if (
                stored.is_custom != item.is_custom
                or stored.attribute_id != item.attribute_id
            ):
                raise ProductAttributeValueImmutableError(item.id)

        attribute_ids = [item.attribute_id for item in items if not item.is_custom]

        duplicate_attribute_id = _first_duplicate(attribute_ids)
        if duplicate_attribute_id is not None:
            raise ProductDuplicateAttributeValueError(duplicate_attribute_id)

        custom_names = [
            item.custom_attribute_name.strip().lower()
            for item in items
            if item.is_custom and item.custom_attribute_name is not None
        ]

        duplicate_name = _first_duplicate(custom_names)
        if duplicate_name is not None:
            raise ProductDuplicateCustomAttributeNameError(duplicate_name)

        category = await category_repository.get_by_id_with_category_attributes(
            product.category_id,
        )
        if category is None:
            raise ProductCategoryNotFoundError()

        category_attributes = {
            item.attribute_id: item for item in category.category_attributes
        }

        for attribute_id in attribute_ids:
            if attribute_id not in category_attributes:
                raise ProductInvalidCategoryAttributeError(attribute_id)

        _validate_option_usage(items, category_attributes)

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
        for item in items:
            if item.is_custom:
                continue

            selected_ids = [selected.option_id for selected in item.selected_options]

            duplicate_selected_id = _first_duplicate(selected_ids)
            if duplicate_selected_id is not None:
                raise ProductInvalidAttributeOptionError(
                    attribute_id=item.attribute_id,
                    option_id=duplicate_selected_id,
                )

            if item.option_id is not None:
                option_ids.append(item.option_id)
            option_ids.extend(selected_ids)

        if option_ids:
            options = await attribute_option_repository.get_by_ids(
                list(dict.fromkeys(option_ids)),
            )
            options_by_id = {option.id: option for option in options}

            for item in items:
                if item.is_custom:
                    continue

                requested = [selected.option_id for selected in item.selected_options]
                if item.option_id is not None:
                    requested.append(item.option_id)

                for option_id in requested:
                    option = options_by_id.get(option_id)
                    if option is None or option.attribute_id != item.attribute_id:
                        raise ProductInvalidAttributeOptionError(
                            attribute_id=item.attribute_id,
                            option_id=option_id,
                        )

        kept_ids = set(item_ids)
        removed = [value for value in existing if value.id not in kept_ids]
        for value in removed:
            await product_repository.delete_attribute_value(value)
        if removed:
            await self.uow.flush()

        updates = [
            (existing_by_id[item.id], item) for item in items if item.id is not None
        ]

        renamed = [
            value
            for value, item in updates
            if item.is_custom
            and (value.custom_attribute_name or "").strip().lower()
            != (item.custom_attribute_name or "").strip().lower()
        ]
        if renamed:
            for value in renamed:
                value.custom_attribute_name = f"tmp-{uuid.uuid4().hex}"
            await self.uow.flush()

        for value, item in updates:
            value.value = item.value
            value.custom_attribute_name = item.custom_attribute_name
            value.custom_attribute_unit = item.custom_attribute_unit
            value.display_order = item.display_order
            value.option_id = None if item.is_custom else item.option_id

            desired_option_ids = (
                set()
                if item.is_custom
                else {selected.option_id for selected in item.selected_options}
            )
            current = {
                selected.option_id: selected for selected in value.selected_options
            }

            for option_id, selected in current.items():
                if option_id not in desired_option_ids:
                    value.selected_options.remove(selected)

            for option_id in desired_option_ids - current.keys():
                value.selected_options.append(
                    ProductAttributeValueOption(
                        id=self.id_generator.generate(),
                        option_id=option_id,
                    )
                )
        if updates:
            await self.uow.flush()

        for item in items:
            if item.id is not None:
                continue
            product_repository.add_attribute_value(
                ProductAttributeValue(
                    id=self.id_generator.generate(),
                    product_id=product.id,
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
            )
        await self.uow.flush()

    async def _sync_media(
        self,
        product_repository: AbstractProductRepository,
        product: Product,
        items: tuple[UpdateProductMediaCommand, ...],
    ) -> None:
        media_asset_repository = self.uow.get_repository(
            AbstractMediaAssetRepository,
        )

        existing = await product_repository.get_media(product.id)
        existing_by_id = {media.id: media for media in existing}

        item_ids = [item.id for item in items if item.id is not None]

        duplicate_id = _first_duplicate(item_ids)
        if duplicate_id is not None:
            raise ProductDuplicateMediaIdError(duplicate_id)

        for media_id in item_ids:
            if media_id not in existing_by_id:
                raise ProductMediaNotFoundError(media_id)

        for item in items:
            if item.id is not None:
                if existing_by_id[item.id].media_asset_id != item.media_asset_id:
                    raise ProductMediaAssetImmutableError(item.id)

        duplicate_asset_id = _first_duplicate(item.media_asset_id for item in items)
        if duplicate_asset_id is not None:
            raise ProductDuplicateMediaAssetError(duplicate_asset_id)

        _ensure_single_primary(item.media_role for item in items)

        new_asset_ids = [item.media_asset_id for item in items if item.id is None]
        if new_asset_ids:
            assets = await media_asset_repository.get_by_ids(new_asset_ids)
            assets_by_id = {asset.id: asset for asset in assets}

            for asset_id in new_asset_ids:
                asset = assets_by_id.get(asset_id)
                if asset is None:
                    raise ProductMediaAssetNotFoundError(str(asset_id))
                if asset.status != MediaStatus.READY:
                    raise ProductMediaAssetNotReadyError(str(asset_id))

        kept_ids = set(item_ids)
        removed = [media for media in existing if media.id not in kept_ids]
        for media in removed:
            await product_repository.delete_media(media)
        if removed:
            await self.uow.flush()

        updates = [
            (existing_by_id[item.id], item) for item in items if item.id is not None
        ]

        demotions = [
            pair for pair in updates if pair[1].media_role != PRIMARY_MEDIA_ROLE
        ]
        promotions = [
            pair for pair in updates if pair[1].media_role == PRIMARY_MEDIA_ROLE
        ]

        for batch in (demotions, promotions):
            for media, item in batch:
                media.media_role = item.media_role
                media.display_order = item.display_order
            if batch:
                await self.uow.flush()

        for item in items:
            if item.id is None:
                product_repository.add_media(
                    ProductMedia(
                        id=self.id_generator.generate(),
                        product_id=product.id,
                        media_asset_id=item.media_asset_id,
                        media_role=item.media_role,
                        display_order=item.display_order,
                    )
                )
        await self.uow.flush()

    @staticmethod
    def _build_primary_image(product: Product) -> ProductListImage | None:
        for product_media in sorted(
            product.media,
            key=lambda item: (item.display_order, str(item.id)),
        ):
            if product_media.media_role != ProductMediaRole.PRIMARY:
                continue

            asset = product_media.media_asset

            if asset.status != MediaStatus.READY:
                continue

            original_file = next(
                (
                    media_file
                    for media_file in asset.files
                    if media_file.file_role == MediaFileRole.ORIGINAL
                ),
                None,
            )

            if original_file is None:
                continue

            primary_location = next(
                (
                    location
                    for location in original_file.storage_locations
                    if location.is_primary
                    and location.status == StorageLocationStatus.READY
                    and location.storage_url
                ),
                None,
            )

            if primary_location is None:
                continue

            return ProductListImage(
                media_asset_id=asset.id,
                url=primary_location.storage_url,
            )

        return None

    async def list_products(
        self,
        query: ListProductsQuery,
    ) -> ListProductsResult:
        product_repository = self.uow.get_repository(
            AbstractProductRepository,
        )

        products, total_items = await product_repository.get_admin_page(query)

        items = tuple(
            ProductListItem(
                product_id=product.id,
                product_code=product.product_code,
                name=product.name,
                slug=product.slug,
                status=product.status,
                category=ProductListCategory(
                    category_id=product.category.id,
                    name=product.category.name,
                    slug=product.category.slug,
                ),
                is_featured=product.is_featured,
                display_order=product.display_order,
                starting_price=product.starting_price,
                currency=product.currency,
                created_at=product.created_at,
                updated_at=product.updated_at,
                primary_image=self._build_primary_image(product),
            )
            for product in products
        )

        total_pages = ceil(total_items / query.page_size) if total_items else 0

        return ListProductsResult(
            items=items,
            page=query.page,
            page_size=query.page_size,
            total_items=total_items,
            total_pages=total_pages,
            has_previous=query.page > 1,
            has_next=query.page < total_pages,
        )

    async def get_by_id(
        self,
        product_id: uuid.UUID,
    ) -> ProductDetailResult:
        product_repository = self.uow.get_repository(
            AbstractProductRepository,
        )

        product = await product_repository.get_admin_detail(product_id)
        if product is None:
            raise ProductNotFoundError(product_id)

        attribute_values = tuple(
            self._build_detail_attribute_value(value)
            for value in sorted(
                product.attribute_values,
                key=lambda item: (item.display_order, str(item.id)),
            )
        )

        variants = tuple(
            ProductDetailVariantItem(
                id=variant.id,
                sku=variant.sku,
                name=variant.name,
                variant_type=variant.variant_type,
                variant_value=variant.variant_value,
                additional_price=variant.additional_price,
                currency=variant.currency,
                display_order=variant.display_order,
                status=variant.status,
            )
            for variant in sorted(
                product.variants,
                key=lambda item: (item.display_order, str(item.id)),
            )
        )

        media = tuple(
            ProductDetailMediaItem(
                id=item.id,
                media_asset_id=item.media_asset_id,
                media_role=item.media_role,
                display_order=item.display_order,
                url=self._resolve_media_url(item),
            )
            for item in sorted(
                product.media,
                key=lambda item: (
                    item.media_role.value,
                    item.display_order,
                    str(item.id),
                ),
            )
        )

        return ProductDetailResult(
            product_id=product.id,
            category=ProductCategorySummary(
                category_id=product.category.id,
                name=product.category.name,
                slug=product.category.slug,
            ),
            product_code=product.product_code,
            name=product.name,
            slug=product.slug,
            short_description=product.short_description,
            description=product.description,
            starting_price=product.starting_price,
            currency=product.currency,
            minimum_order_quantity=product.minimum_order_quantity,
            is_featured=product.is_featured,
            display_order=product.display_order,
            status=product.status,
            published_at=product.published_at,
            created_by=product.created_by,
            updated_by=product.updated_by,
            created_at=product.created_at,
            updated_at=product.updated_at,
            attribute_values=attribute_values,
            variants=variants,
            media=media,
        )

    @staticmethod
    def _build_detail_attribute_value(
        value: ProductAttributeValue,
    ) -> ProductDetailAttributeValueItem:
        attribute = value.attribute

        option = (
            ProductDetailOptionItem(
                option_id=value.option.id,
                label=value.option.label,
                value=value.option.value,
            )
            if value.option is not None
            else None
        )

        selected_options = tuple(
            ProductDetailOptionItem(
                option_id=selected.option.id,
                label=selected.option.label,
                value=selected.option.value,
            )
            for selected in sorted(
                value.selected_options,
                key=lambda item: str(item.option_id),
            )
        )

        return ProductDetailAttributeValueItem(
            id=value.id,
            attribute_id=value.attribute_id,
            attribute_name=attribute.name if attribute else None,
            attribute_slug=attribute.slug if attribute else None,
            attribute_data_type=attribute.data_type.value if attribute else None,
            attribute_unit=attribute.unit if attribute else None,
            is_custom=value.is_custom,
            custom_attribute_name=value.custom_attribute_name,
            custom_attribute_unit=value.custom_attribute_unit,
            value=value.value,
            display_order=value.display_order,
            option=option,
            selected_options=selected_options,
        )

    @staticmethod
    def _resolve_media_url(item: ProductMedia) -> str | None:
        asset = item.media_asset

        if asset.status != MediaStatus.READY:
            return None

        original_file = next(
            (
                media_file
                for media_file in asset.files
                if media_file.file_role == MediaFileRole.ORIGINAL
            ),
            None,
        )
        if original_file is None:
            return None

        location = next(
            (
                candidate
                for candidate in original_file.storage_locations
                if candidate.is_primary
                and candidate.status == StorageLocationStatus.READY
                and candidate.storage_url
            ),
            None,
        )
        return location.storage_url if location is not None else None

    async def list_public_products(
        self,
        query: ListPublicProductsQuery,
    ) -> ListPublicProductsResult:
        uses_price = (
            query.sort in PRICE_SORTS
            or query.min_price is not None
            or query.max_price is not None
        )
        if uses_price and query.currency is None:
            raise PublicProductPriceCurrencyRequiredError()

        if (
            query.min_price is not None
            and query.max_price is not None
            and query.min_price > query.max_price
        ):
            raise PublicProductInvalidPriceRangeError()

        spec = PUBLIC_PRODUCT_SORTS[query.sort]
        direction = "desc" if spec.descending else "asc"

        filter_hash = build_filter_hash(
            search=(query.search or "").strip().lower() or None,
            category_id=query.category_id,
            include_subcategories=query.include_subcategories,
            is_featured=query.is_featured,
            min_price=query.min_price,
            max_price=query.max_price,
            currency=query.currency,
        )

        cursor = (
            decode_cursor(
                query.cursor,
                sort=query.sort.value,
                direction=direction,
                filter_hash=filter_hash,
            )
            if query.cursor
            else None
        )

        product_repository = self.uow.get_repository(
            AbstractProductRepository,
        )

        rows = await product_repository.get_public_page(query, cursor)

        has_next = len(rows) > query.limit
        products = rows[: query.limit]

        next_cursor = (
            encode_cursor(
                CursorPayload(
                    sort=query.sort.value,
                    direction=direction,
                    key=spec.key_of(products[-1]),
                    id=products[-1].id,
                    filter_hash=filter_hash,
                )
            )
            if has_next and products
            else None
        )

        items = tuple(
            PublicProductListItem(
                product_id=product.id,
                product_code=product.product_code,
                name=product.name,
                slug=product.slug,
                short_description=product.short_description,
                category=PublicProductListCategory(
                    category_id=product.category.id,
                    name=product.category.name,
                    slug=product.category.slug,
                ),
                is_featured=product.is_featured,
                starting_price=product.starting_price,
                currency=product.currency,
                primary_image=(
                    PublicProductListImage(url=url)
                    if (url := resolve_primary_image_url(product)) is not None
                    else None
                ),
            )
            for product in products
        )

        return ListPublicProductsResult(
            items=items,
            limit=query.limit,
            has_next=has_next,
            next_cursor=next_cursor,
        )

    async def get_public_product(
        self,
        product_id: uuid.UUID,
    ) -> PublicProductDetailResult:
        product_repository = self.uow.get_repository(
            AbstractProductRepository,
        )

        product = await product_repository.get_public_detail(product_id)
        if product is None:
            raise ProductNotFoundError(product_id)

        attribute_values = tuple(
            self._build_public_attribute_value(value)
            for value in sorted(
                product.attribute_values,
                key=lambda item: (item.display_order, str(item.id)),
            )
        )

        variants = tuple(
            PublicProductDetailVariant(
                id=variant.id,
                sku=variant.sku,
                name=variant.name,
                variant_type=variant.variant_type,
                variant_value=variant.variant_value,
                additional_price=variant.additional_price,
                currency=variant.currency,
                display_order=variant.display_order,
            )
            for variant in sorted(
                product.variants,
                key=lambda item: (item.display_order, str(item.id)),
            )
        )

        media = tuple(
            PublicProductDetailMedia(
                id=item.id,
                media_asset_id=item.media_asset_id,
                media_role=item.media_role,
                display_order=item.display_order,
                url=url,
            )
            for item in sorted(
                product.media,
                key=lambda item: (
                    item.media_role.value,
                    item.display_order,
                    str(item.id),
                ),
            )
            if (url := resolve_media_url(item)) is not None
        )

        return PublicProductDetailResult(
            product_id=product.id,
            category=PublicProductListCategory(
                category_id=product.category.id,
                name=product.category.name,
                slug=product.category.slug,
            ),
            product_code=product.product_code,
            name=product.name,
            slug=product.slug,
            short_description=product.short_description,
            description=product.description,
            starting_price=product.starting_price,
            currency=product.currency,
            minimum_order_quantity=product.minimum_order_quantity,
            is_featured=product.is_featured,
            published_at=product.published_at,
            attribute_values=attribute_values,
            variants=variants,
            media=media,
        )

    @staticmethod
    def _build_public_attribute_value(
        value: ProductAttributeValue,
    ) -> PublicProductDetailAttributeValue:
        attribute = value.attribute

        option = (
            PublicProductDetailOption(
                option_id=value.option.id,
                label=value.option.label,
                value=value.option.value,
            )
            if value.option is not None
            else None
        )

        selected_options = tuple(
            PublicProductDetailOption(
                option_id=selected.option.id,
                label=selected.option.label,
                value=selected.option.value,
            )
            for selected in sorted(
                value.selected_options,
                key=lambda item: str(item.option_id),
            )
        )

        return PublicProductDetailAttributeValue(
            id=value.id,
            attribute_id=value.attribute_id,
            attribute_name=attribute.name if attribute else None,
            attribute_slug=attribute.slug if attribute else None,
            attribute_data_type=attribute.data_type.value if attribute else None,
            attribute_unit=attribute.unit if attribute else None,
            is_custom=value.is_custom,
            custom_attribute_name=value.custom_attribute_name,
            custom_attribute_unit=value.custom_attribute_unit,
            value=value.value,
            display_order=value.display_order,
            option=option,
            selected_options=selected_options,
        )

    async def publish(
        self,
        product_id: uuid.UUID,
        *,
        updated_by: uuid.UUID | None = None,
    ) -> ProductDetailResult:
        product_repository = self.uow.get_repository(
            AbstractProductRepository,
        )
        category_repository = self.uow.get_repository(
            AbstractProductCategoryRepository,
        )
        media_asset_repository = self.uow.get_repository(
            AbstractMediaAssetRepository,
        )

        product = await product_repository.get_by_id_for_update(product_id)
        if product is None:
            raise ProductNotFoundError(product_id)

        if product.status != RecordStatus.DRAFT:
            raise ProductInvalidStatusTransitionError(
                current_status=product.status.value,
                requested_status=RecordStatus.PUBLISHED.value,
            )

        category = await category_repository.get_by_id_with_category_attributes(
            product.category_id,
        )
        if category is None:
            raise ProductCategoryNotFoundError()

        if category.status != ProductCategoryStatus.ACTIVE:
            raise ProductCategoryNotActiveError(category.id)

        # Validate required attributes and category membership.
        attribute_values = await product_repository.get_attribute_values(product.id)

        category_attributes = {
            item.attribute_id: item for item in category.category_attributes
        }

        provided_attribute_ids: set[uuid.UUID] = set()

        for value in attribute_values:
            if value.is_custom:
                continue

            if value.attribute_id is None:
                raise ProductInvalidCategoryAttributeError(product.category_id)

            category_attribute = category_attributes.get(value.attribute_id)
            if category_attribute is None:
                raise ProductInvalidCategoryAttributeError(value.attribute_id)

            provided_attribute_ids.add(value.attribute_id)

            data_type = category_attribute.attribute.data_type
            has_option_id = value.option_id is not None
            selected_option_ids = [
                selected.option_id for selected in value.selected_options
            ]

            duplicate_option_id = _first_duplicate(selected_option_ids)
            if duplicate_option_id is not None:
                raise ProductInvalidAttributeOptionError(
                    attribute_id=value.attribute_id,
                    option_id=duplicate_option_id,
                )

            if data_type == AttributeDataType.SELECT:
                if int(has_option_id) + len(selected_option_ids) > 1:
                    raise ProductInvalidAttributeOptionUsageError(
                        attribute_id=value.attribute_id,
                        data_type=data_type.value,
                    )
            elif data_type == AttributeDataType.MULTI_SELECT:
                if has_option_id:
                    raise ProductInvalidAttributeOptionUsageError(
                        attribute_id=value.attribute_id,
                        data_type=data_type.value,
                    )
            elif has_option_id or selected_option_ids:
                raise ProductInvalidAttributeOptionUsageError(
                    attribute_id=value.attribute_id,
                    data_type=data_type.value,
                )

            available_option_ids = {
                option.id for option in category_attribute.attribute.options
            }

            requested_option_ids = selected_option_ids.copy()
            if value.option_id is not None:
                requested_option_ids.append(value.option_id)

            for option_id in requested_option_ids:
                if option_id not in available_option_ids:
                    raise ProductInvalidAttributeOptionError(
                        attribute_id=value.attribute_id,
                        option_id=option_id,
                    )

        for category_attribute in category.category_attributes:
            if (
                category_attribute.is_required
                and category_attribute.attribute_id not in provided_attribute_ids
            ):
                raise ProductMissingRequiredAttributeError(
                    category_attribute.attribute_id,
                )

        # Require one primary media image.
        media = await product_repository.get_media(product.id)

        primary_media = [
            item for item in media if item.media_role == PRIMARY_MEDIA_ROLE
        ]

        if not primary_media:
            raise ProductPrimaryMediaRequiredError()

        primary_asset_id = primary_media[0].media_asset_id
        assets = await media_asset_repository.get_by_ids([primary_asset_id])
        primary_asset = next(
            (asset for asset in assets if asset.id == primary_asset_id),
            None,
        )

        if primary_asset is None:
            raise ProductMediaAssetNotFoundError(primary_asset_id)

        if primary_asset.status != MediaStatus.READY:
            raise ProductMediaAssetNotReadyError(primary_asset_id)

        product.status = RecordStatus.PUBLISHED
        product.published_at = datetime.now(UTC)
        product.updated_by = updated_by
        product.updated_at = datetime.now(UTC)

        await self.uow.flush()

        return await self.get_by_id(product.id)

    async def unpublish(
        self,
        product_id: uuid.UUID,
        *,
        updated_by: uuid.UUID | None = None,
    ) -> ProductDetailResult:
        product_repository = self.uow.get_repository(
            AbstractProductRepository,
        )

        product = await product_repository.get_by_id_for_update(product_id)
        if product is None:
            raise ProductNotFoundError(product_id)

        if product.status != RecordStatus.PUBLISHED:
            raise ProductInvalidStatusTransitionError(
                current_status=product.status.value,
                requested_status=RecordStatus.DRAFT.value,
            )

        now = datetime.now(UTC)

        product.status = RecordStatus.DRAFT
        product.published_at = None
        product.updated_by = updated_by
        product.updated_at = now

        await self.uow.flush()

        return await self.get_by_id(product.id)

    async def archive(
        self,
        product_id: uuid.UUID,
        *,
        updated_by: uuid.UUID | None = None,
    ) -> ProductDetailResult:
        product_repository = self.uow.get_repository(
            AbstractProductRepository,
        )

        product = await product_repository.get_by_id_for_update(product_id)
        if product is None:
            raise ProductNotFoundError(product_id)

        if product.status == RecordStatus.ARCHIVED:
            raise ProductInvalidStatusTransitionError(
                current_status=product.status.value,
                requested_status=RecordStatus.ARCHIVED.value,
            )

        now = datetime.now(UTC)

        product.status = RecordStatus.ARCHIVED
        product.published_at = None
        product.updated_by = updated_by
        product.updated_at = now

        await self.uow.flush()

        return await self.get_by_id(product.id)

    async def restore(
        self,
        product_id: uuid.UUID,
        *,
        updated_by: uuid.UUID | None = None,
    ) -> ProductDetailResult:
        product_repository = self.uow.get_repository(
            AbstractProductRepository,
        )

        product = await product_repository.get_by_id_for_update(product_id)
        if product is None:
            raise ProductNotFoundError(product_id)

        if product.status != RecordStatus.ARCHIVED:
            raise ProductInvalidStatusTransitionError(
                current_status=product.status.value,
                requested_status=RecordStatus.DRAFT.value,
            )

        now = datetime.now(UTC)

        product.status = RecordStatus.DRAFT
        product.published_at = None
        product.updated_by = updated_by
        product.updated_at = now

        await self.uow.flush()

        return await self.get_by_id(product.id)

    async def bulk_publish(
        self,
        command: ProductLifecycleCommand,
    ) -> tuple[ProductLifecycleItemResult, ...]:
        return await self._bulk_lifecycle(
            command,
            operation=self.publish,
            target_status=RecordStatus.PUBLISHED,
        )

    async def bulk_unpublish(
        self,
        command: ProductLifecycleCommand,
    ) -> tuple[ProductLifecycleItemResult, ...]:
        return await self._bulk_lifecycle(
            command,
            operation=self.unpublish,
            target_status=RecordStatus.DRAFT,
        )

    async def bulk_archive(
        self,
        command: ProductLifecycleCommand,
    ) -> tuple[ProductLifecycleItemResult, ...]:
        return await self._bulk_lifecycle(
            command,
            operation=self.archive,
            target_status=RecordStatus.ARCHIVED,
        )

    async def bulk_restore(
        self,
        command: ProductLifecycleCommand,
    ) -> tuple[ProductLifecycleItemResult, ...]:
        return await self._bulk_lifecycle(
            command,
            operation=self.restore,
            target_status=RecordStatus.DRAFT,
        )

    async def _bulk_lifecycle(
        self,
        command: ProductLifecycleCommand,
        *,
        operation: Callable[..., Awaitable[ProductDetailResult]],
        target_status: RecordStatus,
    ) -> tuple[ProductLifecycleItemResult, ...]:
        results: list[ProductLifecycleItemResult] = []

        for product_id in command.product_ids:
            try:
                product = await operation(
                    product_id,
                    updated_by=command.updated_by,
                )
            except AppError as exc:
                results.append(
                    ProductLifecycleItemResult(
                        product_id=product_id,
                        success=False,
                        error_code=exc.error_code,
                        error_message=exc.message,
                    )
                )
            else:
                results.append(
                    ProductLifecycleItemResult(
                        product_id=product_id,
                        success=True,
                        status=product.status,
                    )
                )

        return tuple(results)
