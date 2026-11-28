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