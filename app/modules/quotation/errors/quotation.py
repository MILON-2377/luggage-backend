from app.core.errors.base import ConflictError, NotFoundError, ValidationError


class QuotationInquiryNotFoundError(NotFoundError):
    error_code = "QUOTATION_INQUIRY_NOT_FOUND"

    def __init__(self, inquiry_id: str) -> None:
        super().__init__(f"Inquiry '{inquiry_id}' was not found.")


class QuotationInvalidValidUntilError(ValidationError):
    error_code = "QUOTATION_INVALID_VALID_UNTIL"

    def __init__(self) -> None:
        super().__init__("Quotation validity date must be in the future.")


class QuotationNotFoundError(NotFoundError):
    error_code = "QUOTATION_NOT_FOUND"

    def __init__(self, quotation_id: str) -> None:
        super().__init__(f"Quotation '{quotation_id}' was not found.")


class QuotationInvalidStatusError(ConflictError):
    error_code = "QUOTATION_INVALID_STATUS"

    def __init__(self) -> None:
        super().__init__(
            "Quotation versions can only be created or updated for a draft quotation."
        )


class QuotationVersionDiscountExceededError(ValidationError):
    error_code = "QUOTATION_VERSION_DISCOUNT_EXCEEDED"

    def __init__(self) -> None:
        super().__init__("Quotation discount cannot exceed the subtotal.")


class QuotationVersionNotFoundError(NotFoundError):
    error_code = "QUOTATION_VERSION_NOT_FOUND"

    def __init__(self, quotation_id: str) -> None:
        super().__init__(
            f"Current version for quotation '{quotation_id}' was not found."
        )


class QuotationCannotBeSentError(ConflictError):
    error_code = "QUOTATION_CANNOT_BE_SENT"

    def __init__(self) -> None:
        super().__init__(
            "Only draft or previously sent quotations with a current version can be sent."
        )



class QuotationInvalidDateRangeError(ValidationError):
    error_code = "QUOTATION_INVALID_DATE_RANGE"

    def __init__(self) -> None:
        super().__init__("created_from must be earlier than or equal to created_to.")