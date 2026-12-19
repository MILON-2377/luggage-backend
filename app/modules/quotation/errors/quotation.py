from app.core.errors.base import ConflictError, NotFoundError, ValidationError


class QuotationInquiryNotFoundError(NotFoundError):
    error_code = "QUOTATION_INQUIRY_NOT_FOUND"

    def __init__(self, inquiry_id: str) -> None:
        super().__init__(f"Inquiry '{inquiry_id}' was not found.")


class QuotationInquiryNotQuotableError(ConflictError):
    error_code = "QUOTATION_INQUIRY_NOT_QUOTABLE"

    def __init__(self, inquiry_status: str) -> None:
        super().__init__(
            f"A quotation cannot be created for an inquiry with status "
            f"'{inquiry_status}'."
        )


class QuotationDraftAlreadyExistsError(ConflictError):
    error_code = "QUOTATION_DRAFT_ALREADY_EXISTS"

    def __init__(self, inquiry_id: str) -> None:
        super().__init__(f"Inquiry '{inquiry_id}' already has a draft quotation.")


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


class QuotationItemsNotPricedError(ValidationError):
    error_code = "QUOTATION_ITEMS_NOT_PRICED"

    def __init__(self) -> None:
        super().__init__(
            "Every quotation item must have a unit price greater than zero "
            "before the quotation can be sent."
        )

class QuotationInvalidDateRangeError(ValidationError):
    error_code = "QUOTATION_INVALID_DATE_RANGE"

    def __init__(self) -> None:
        super().__init__("created_from must be earlier than or equal to created_to.")


class QuotationCannotExtendValidityError(ConflictError):
    error_code = "QUOTATION_CANNOT_EXTEND_VALIDITY"

    def __init__(self) -> None:
        super().__init__(
            "Only sent or expired quotations can have their validity extended."
        )


class QuotationInvalidExtendedValidUntilError(ValidationError):
    error_code = "QUOTATION_INVALID_EXTENDED_VALID_UNTIL"

    def __init__(self) -> None:
        super().__init__(
            "The new validity date must be in the future "
            "and later than the current validity date."
        )


class QuotationCannotBeCancelledError(ConflictError):
    error_code = "QUOTATION_CANNOT_BE_CANCELLED"

    def __init__(self) -> None:
        super().__init__("Only draft, sent or expired quotations can be cancelled.")


class QuotationAccessTokenNotFoundError(NotFoundError):
    error_code = "QUOTATION_ACCESS_TOKEN_NOT_FOUND"

    def __init__(self, token_id: str) -> None:
        super().__init__(f"Quotation access token '{token_id}' was not found.")


class QuotationCannotBeAcceptedError(ConflictError):
    error_code = "QUOTATION_CANNOT_BE_ACCEPTED"

    def __init__(self) -> None:
        super().__init__("Only sent quotations can be accepted.")


class QuotationValidityExpiredError(ConflictError):
    error_code = "QUOTATION_VALIDITY_EXPIRED"

    def __init__(self) -> None:
        super().__init__("The quotation validity period has expired.")


class QuotationInvalidAcceptanceMethodError(ValidationError):
    error_code = "QUOTATION_INVALID_ACCEPTANCE_METHOD"

    def __init__(self) -> None:
        super().__init__(
            "Web link acceptance can only be recorded by the customer."
        )



class QuotationCannotBeRejectedError(ConflictError):
    error_code = "QUOTATION_CANNOT_BE_REJECTED"

    def __init__(self) -> None:
        super().__init__("Only sent quotations can be rejected.")


class QuotationInvalidRejectionMethodError(ValidationError):
    error_code = "QUOTATION_INVALID_REJECTION_METHOD"

    def __init__(self) -> None:
        super().__init__(
            "Web link rejection can only be recorded by the customer."
        )



class QuotationChangeRequestNotFoundError(NotFoundError):
    error_code = "QUOTATION_CHANGE_REQUEST_NOT_FOUND"

    def __init__(self, change_request_id: str) -> None:
        super().__init__(f"Change request '{change_request_id}' was not found.")


class QuotationChangeRequestAlreadyClosedError(ConflictError):
    error_code = "QUOTATION_CHANGE_REQUEST_ALREADY_CLOSED"

    def __init__(self) -> None:
        super().__init__("Only open change requests can be resolved or dismissed.")


class QuotationInvalidChangeRequestStatusError(ValidationError):
    error_code = "QUOTATION_INVALID_CHANGE_REQUEST_STATUS"

    def __init__(self) -> None:
        super().__init__("A change request can only be set to resolved or dismissed.")