from app.core.errors.base import ConflictError, NotFoundError, ValidationError


class ProductAttributeNameConflictError(ConflictError):
    def __init__(self) -> None:
        super().__init__("A product attribute with this name already exists.")


class ProductAttributeSlugConflictError(ConflictError):
    def __init__(self) -> None:
        super().__init__("A product attribute with this slug already exists.")


class ProductAttributeInvalidOptionsError(ValidationError):
    def __init__(self) -> None:
        super().__init__(
            "Options can only be provided for select or multi-select attributes."
        )


class ProductAttributeDuplicateOptionValueError(ValidationError):
    def __init__(self) -> None:
        super().__init__(
            "Duplicate option values are not allowed for a product attribute."
        )


class ProductAttributeInvalidUnitError(ValidationError):
    def __init__(self) -> None:
        super().__init__("A unit can only be provided for number attributes.")


class ProductAttributeInvalidCustomAllowedError(ValidationError):
    def __init__(self) -> None:
        super().__init__(
            "Custom values are only allowed for select or multi-select attributes."
        )


class ProductAttributeNotFoundError(NotFoundError):
    def __init__(self) -> None:
        super().__init__("Product attribute not found.")


class ProductAttributeOptionInUseError(ConflictError):
    def __init__(self) -> None:
        super().__init__(
            "An option referenced by existing product values cannot be removed."
        )


class ProductAttributeDataTypeInUseError(ConflictError):
    def __init__(self) -> None:
        super().__init__("The data type cannot be changed while product values exist.")


class ProductAttributeInUseError(ConflictError):
    def __init__(self) -> None:
        super().__init__(
            "This product attribute is assigned to one or more categories "
            "or used by existing product values and cannot be deleted."
        )
