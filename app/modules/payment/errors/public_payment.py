from app.core.errors.base import ConflictError, NotFoundError, ValidationError


class PublicPaymentAccessTokenNotFoundError(NotFoundError):
    error_code = "PUBLIC_PAYMENT_ACCESS_TOKEN_NOT_FOUND"

    def __init__(self) -> None:
        super().__init__("The payment link is invalid.")


class PublicPaymentAccessTokenRevokedError(ConflictError):
    error_code = "PUBLIC_PAYMENT_ACCESS_TOKEN_REVOKED"

    def __init__(self) -> None:
        super().__init__("The payment link is no longer active.")


class PublicPaymentAccessTokenExpiredError(ConflictError):
    error_code = "PUBLIC_PAYMENT_ACCESS_TOKEN_EXPIRED"

    def __init__(self) -> None:
        super().__init__("The payment link has expired.")


class PublicPaymentAlreadyPaidError(ConflictError):
    error_code = "PUBLIC_PAYMENT_ALREADY_PAID"

    def __init__(self) -> None:
        super().__init__("This payment has already been completed.")


class PublicPaymentCancelledError(ConflictError):
    error_code = "PUBLIC_PAYMENT_CANCELLED"

    def __init__(self) -> None:
        super().__init__("This payment request has been cancelled.")


class PublicPaymentExpiredError(ConflictError):
    error_code = "PUBLIC_PAYMENT_EXPIRED"

    def __init__(self) -> None:
        super().__init__("This payment request has expired.")


class PublicPaymentNotPayableError(ConflictError):
    error_code = "PUBLIC_PAYMENT_NOT_PAYABLE"

    def __init__(self) -> None:
        super().__init__("This payment request cannot be paid right now.")


class PublicPaymentMethodNotSupportedError(ValidationError):
    error_code = "PUBLIC_PAYMENT_METHOD_NOT_SUPPORTED"

    def __init__(self) -> None:
        super().__init__(
            "The selected payment method is not available for this payment."
        )


class PublicPaymentCheckoutUnavailableError(ConflictError):
    error_code = "PUBLIC_PAYMENT_CHECKOUT_UNAVAILABLE"

    def __init__(self) -> None:
        super().__init__(
            "The payment could not be started. Please try again shortly."
        )


class PublicPaymentQuotationUnavailableError(NotFoundError):
    error_code = "PUBLIC_PAYMENT_QUOTATION_UNAVAILABLE"

    def __init__(self) -> None:
        super().__init__("The payment link is invalid.")