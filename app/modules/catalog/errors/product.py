import uuid

from app.core.errors.base import ConflictError, NotFoundError, ValidationError


class ProductNotFoundError(NotFoundError):
    error_code = "PRODUCT_NOT_FOUND"
    default_message = "Product not found."

    def __init__(self, product_id: uuid.UUID) -> None:
        self.product_id = product_id
        super().__init__(details={"product_id": str(product_id)})


class ProductCodeAlreadyExistsError(ConflictError):
    error_code = "PRODUCT_CODE_ALREADY_EXISTS"
    default_message = "Product code already exists."

    def __init__(self, product_code: str) -> None:
        self.product_code = product_code
        super().__init__(details={"product_code": product_code})


class ProductSlugAlreadyExistsError(ConflictError):
    error_code = "PRODUCT_SLUG_ALREADY_EXISTS"
    default_message = "Product slug already exists."

    def __init__(self, slug: str) -> None:
        self.slug = slug
        super().__init__(details={"slug": slug})


class ProductVariantSkuAlreadyExistsError(ConflictError):
    error_code = "PRODUCT_VARIANT_SKU_ALREADY_EXISTS"
    default_message = "Product variant SKU already exists."

    def __init__(self, sku: str) -> None:
        self.sku = sku
        super().__init__(details={"sku": sku})


class ProductDuplicateVariantSkuError(ValidationError):
    error_code = "PRODUCT_DUPLICATE_VARIANT_SKU"
    default_message = "The product contains duplicate variant SKUs."

    def __init__(self, sku: str) -> None:
        self.sku = sku
        super().__init__(details={"sku": sku})


class ProductDuplicateAttributeValueError(ValidationError):
    error_code = "PRODUCT_DUPLICATE_ATTRIBUTE_VALUE"
    default_message = "The product contains duplicate attribute values."

    def __init__(self, attribute_id: uuid.UUID) -> None:
        self.attribute_id = attribute_id
        super().__init__(details={"attribute_id": str(attribute_id)})


class ProductInvalidCategoryAttributeError(ValidationError):
    error_code = "PRODUCT_INVALID_CATEGORY_ATTRIBUTE"
    default_message = (
        "The attribute is not assigned to the product's selected category."
    )

    def __init__(self, attribute_id: uuid.UUID) -> None:
        self.attribute_id = attribute_id
        super().__init__(details={"attribute_id": str(attribute_id)})


class ProductMissingRequiredAttributeError(ValidationError):
    error_code = "PRODUCT_MISSING_REQUIRED_ATTRIBUTE"
    default_message = "A required category attribute is missing."

    def __init__(self, attribute_id: uuid.UUID) -> None:
        self.attribute_id = attribute_id
        super().__init__(details={"attribute_id": str(attribute_id)})


class ProductInvalidAttributeOptionError(ValidationError):
    error_code = "PRODUCT_INVALID_ATTRIBUTE_OPTION"
    default_message = (
        "One or more selected options do not belong to the specified attribute."
    )

    def __init__(
        self,
        *,
        attribute_id: uuid.UUID,
        option_id: uuid.UUID,
    ) -> None:
        self.attribute_id = attribute_id
        self.option_id = option_id
        super().__init__(
            details={
                "attribute_id": str(attribute_id),
                "option_id": str(option_id),
            }
        )


class ProductDuplicateMediaAssetError(ValidationError):
    error_code = "PRODUCT_DUPLICATE_MEDIA_ASSET"
    default_message = "A media asset cannot be attached to a product more than once."

    def __init__(self, media_asset_id: uuid.UUID) -> None:
        self.media_asset_id = media_asset_id
        super().__init__(details={"media_asset_id": str(media_asset_id)})


class ProductMediaAssetNotFoundError(ValidationError):
    error_code = "PRODUCT_MEDIA_ASSET_NOT_FOUND"
    default_message = "The specified media asset was not found."

    def __init__(self, media_asset_id: uuid.UUID | str) -> None:
        self.media_asset_id = str(media_asset_id)
        super().__init__(details={"media_asset_id": self.media_asset_id})


class ProductMediaAssetNotReadyError(ConflictError):
    error_code = "PRODUCT_MEDIA_ASSET_NOT_READY"
    default_message = "The specified media asset is not ready."

    def __init__(self, media_asset_id: uuid.UUID | str) -> None:
        self.media_asset_id = str(media_asset_id)
        super().__init__(details={"media_asset_id": self.media_asset_id})


class ProductPriceCurrencyMismatchError(ValidationError):
    error_code = "PRODUCT_PRICE_CURRENCY_MISMATCH"
    default_message = "starting_price and currency must be set together."

    def __init__(self) -> None:
        super().__init__(details={})


class ProductDuplicateVariantOptionError(ValidationError):
    error_code = "PRODUCT_DUPLICATE_VARIANT_OPTION"
    default_message = "The product contains duplicate variant type and value pairs."

    def __init__(self, variant_type: str, variant_value: str) -> None:
        self.variant_type = variant_type
        self.variant_value = variant_value
        super().__init__(
            details={
                "variant_type": variant_type,
                "variant_value": variant_value,
            }
        )


class ProductDuplicateVariantIdError(ValidationError):
    error_code = "PRODUCT_DUPLICATE_VARIANT_ID"
    default_message = "The same variant id was sent more than once."

    def __init__(self, variant_id: uuid.UUID) -> None:
        self.variant_id = variant_id
        super().__init__(details={"variant_id": str(variant_id)})


class ProductVariantNotFoundError(ValidationError):
    error_code = "PRODUCT_VARIANT_NOT_FOUND"
    default_message = "The variant does not exist on this product."

    def __init__(self, variant_id: uuid.UUID) -> None:
        self.variant_id = variant_id
        super().__init__(details={"variant_id": str(variant_id)})


class ProductDuplicateAttributeValueIdError(ValidationError):
    error_code = "PRODUCT_DUPLICATE_ATTRIBUTE_VALUE_ID"
    default_message = "The same attribute value id was sent more than once."

    def __init__(self, attribute_value_id: uuid.UUID) -> None:
        self.attribute_value_id = attribute_value_id
        super().__init__(details={"attribute_value_id": str(attribute_value_id)})


class ProductAttributeValueNotFoundError(ValidationError):
    error_code = "PRODUCT_ATTRIBUTE_VALUE_NOT_FOUND"
    default_message = "The attribute value does not exist on this product."

    def __init__(self, attribute_value_id: uuid.UUID) -> None:
        self.attribute_value_id = attribute_value_id
        super().__init__(details={"attribute_value_id": str(attribute_value_id)})


class ProductAttributeValueImmutableError(ValidationError):
    error_code = "PRODUCT_ATTRIBUTE_VALUE_IMMUTABLE"
    default_message = (
        "attribute_id and is_custom cannot be changed on an existing value. "
        "Omit the id to replace it."
    )

    def __init__(self, attribute_value_id: uuid.UUID) -> None:
        self.attribute_value_id = attribute_value_id
        super().__init__(details={"attribute_value_id": str(attribute_value_id)})


class ProductDuplicateCustomAttributeNameError(ValidationError):
    error_code = "PRODUCT_DUPLICATE_CUSTOM_ATTRIBUTE_NAME"
    default_message = "The product contains duplicate custom attribute names."

    def __init__(self, name: str) -> None:
        self.name = name
        super().__init__(details={"name": name})


class ProductDuplicateMediaIdError(ValidationError):
    error_code = "PRODUCT_DUPLICATE_MEDIA_ID"
    default_message = "The same media id was sent more than once."

    def __init__(self, media_id: uuid.UUID) -> None:
        self.media_id = media_id
        super().__init__(details={"media_id": str(media_id)})


class ProductMediaNotFoundError(ValidationError):
    error_code = "PRODUCT_MEDIA_NOT_FOUND"
    default_message = "The media link does not exist on this product."

    def __init__(self, media_id: uuid.UUID) -> None:
        self.media_id = media_id
        super().__init__(details={"media_id": str(media_id)})


class ProductMediaAssetImmutableError(ValidationError):
    error_code = "PRODUCT_MEDIA_ASSET_IMMUTABLE"
    default_message = (
        "media_asset_id cannot be changed on an existing media link. "
        "Omit the id to replace it."
    )

    def __init__(self, media_id: uuid.UUID) -> None:
        self.media_id = media_id
        super().__init__(details={"media_id": str(media_id)})


class ProductMultiplePrimaryMediaError(ValidationError):
    error_code = "PRODUCT_MULTIPLE_PRIMARY_MEDIA"
    default_message = "A product can have only one primary media."

    def __init__(self) -> None:
        super().__init__(details={})


class ProductInvalidAttributeOptionUsageError(ValidationError):
    error_code = "PRODUCT_INVALID_ATTRIBUTE_OPTION_USAGE"
    default_message = "The options sent do not match the attribute's data type."

    def __init__(
        self,
        *,
        attribute_id: uuid.UUID,
        data_type: str,
        message: str | None = None,
    ) -> None:
        self.attribute_id = attribute_id
        self.data_type = data_type
        super().__init__(
            message,
            details={
                "attribute_id": str(attribute_id),
                "data_type": data_type,
            },
        )


class PublicProductPriceCurrencyRequiredError(ValidationError):
    error_code = "PUBLIC_PRODUCT_PRICE_CURRENCY_REQUIRED"
    default_message = "currency is required to sort or filter by price."

    def __init__(self) -> None:
        super().__init__(details={})


class PublicProductInvalidPriceRangeError(ValidationError):
    error_code = "PUBLIC_PRODUCT_INVALID_PRICE_RANGE"
    default_message = "min_price must not be greater than max_price."

    def __init__(self) -> None:
        super().__init__(details={})


class ProductInvalidStatusTransitionError(ConflictError):
    error_code = "PRODUCT_INVALID_STATUS_TRANSITION"
    default_message = "The product cannot transition to the requested status."

    def __init__(
        self,
        *,
        current_status: str,
        requested_status: str,
    ) -> None:
        self.current_status = current_status
        self.requested_status = requested_status
        super().__init__(
            details={
                "current_status": current_status,
                "requested_status": requested_status,
            }
        )


class ProductPrimaryMediaRequiredError(ValidationError):
    error_code = "PRODUCT_PRIMARY_MEDIA_REQUIRED"
    default_message = "A primary media image is required to publish a product."

    def __init__(self) -> None:
        super().__init__(details={})


class ProductCategoryNotActiveError(ConflictError):
    error_code = "PRODUCT_CATEGORY_NOT_ACTIVE"
    default_message = "The product's category must be active before publishing."

    def __init__(self, category_id: uuid.UUID) -> None:
        self.category_id = category_id
        super().__init__(
            details={"category_id": str(category_id)},
        )