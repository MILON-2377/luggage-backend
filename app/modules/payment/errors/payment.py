from app.core.errors.base import ConflictError, NotFoundError, ValidationError


class PaymentQuotationNotFoundError(NotFoundError):
    error_code = "PAYMENT_QUOTATION_NOT_FOUND"

    def __init__(self, quotation_id: str) -> None:
        super().__init__(f"Quotation '{quotation_id}' was not found.")


class PaymentQuotationNotAcceptedError(ConflictError):
    error_code = "PAYMENT_QUOTATION_NOT_ACCEPTED"

    def __init__(self) -> None:
        super().__init__("Payments can only be requested for accepted quotations.")


class PaymentQuotationAcceptanceNotFoundError(NotFoundError):
    error_code = "PAYMENT_QUOTATION_ACCEPTANCE_NOT_FOUND"

    def __init__(self, quotation_id: str) -> None:
        super().__init__(
            f"Acceptance record for quotation '{quotation_id}' was not found."
        )


class PaymentRequestNotFoundError(NotFoundError):
    error_code = "PAYMENT_REQUEST_NOT_FOUND"

    def __init__(self, payment_request_id: str) -> None:
        super().__init__(f"Payment request '{payment_request_id}' was not found.")


class PaymentTransactionNotFoundError(NotFoundError):
    error_code = "PAYMENT_TRANSACTION_NOT_FOUND"

    def __init__(self, transaction_id: str) -> None:
        super().__init__(f"Payment transaction '{transaction_id}' was not found.")


class PaymentRefundNotFoundError(NotFoundError):
    error_code = "PAYMENT_REFUND_NOT_FOUND"

    def __init__(self, refund_id: str) -> None:
        super().__init__(f"Payment refund '{refund_id}' was not found.")


class PaymentAccessTokenNotFoundError(NotFoundError):
    error_code = "PAYMENT_ACCESS_TOKEN_NOT_FOUND"

    def __init__(self, token_id: str) -> None:
        super().__init__(f"Payment access token '{token_id}' was not found.")


class PaymentInvalidDateRangeError(ValidationError):
    error_code = "PAYMENT_INVALID_DATE_RANGE"

    def __init__(self) -> None:
        super().__init__("created_from must be earlier than or equal to created_to.")


class PaymentInvalidDueDateError(ValidationError):
    error_code = "PAYMENT_INVALID_DUE_DATE"

    def __init__(self) -> None:
        super().__init__("Payment due date must be in the future.")


class PaymentInvalidAmountError(ValidationError):
    error_code = "PAYMENT_INVALID_AMOUNT"

    def __init__(self) -> None:
        super().__init__("Payment amount must be greater than zero.")


class PaymentInstallmentNumberInvalidError(ValidationError):
    error_code = "PAYMENT_INSTALLMENT_NUMBER_INVALID"

    def __init__(self) -> None:
        super().__init__(
            "An installment number is required for installment payments "
            "and not allowed for other payment types."
        )


class PaymentInstallmentNumberConflictError(ConflictError):
    error_code = "PAYMENT_INSTALLMENT_NUMBER_CONFLICT"

    def __init__(self, installment_number: int) -> None:
        super().__init__(
            f"An active payment request already exists for installment "
            f"{installment_number}."
        )


class PaymentFullAmountMismatchError(ValidationError):
    error_code = "PAYMENT_FULL_AMOUNT_MISMATCH"

    def __init__(self) -> None:
        super().__init__(
            "A full payment request must equal the quotation total amount."
        )


class PaymentAmountExceedsQuotationTotalError(ValidationError):
    error_code = "PAYMENT_AMOUNT_EXCEEDS_QUOTATION_TOTAL"

    def __init__(self) -> None:
        super().__init__(
            "The total of active payment requests cannot exceed the quotation "
            "total amount."
        )


class PaymentCurrencyMismatchError(ValidationError):
    error_code = "PAYMENT_CURRENCY_MISMATCH"

    def __init__(self, expected: str) -> None:
        super().__init__(f"Payment currency must match the quotation currency '{expected}'.")


class PaymentRequestInvalidStatusError(ConflictError):
    error_code = "PAYMENT_REQUEST_INVALID_STATUS"

    def __init__(self, current_status: str, requested_status: str) -> None:
        super().__init__(
            f"Payment request cannot move from '{current_status}' to "
            f"'{requested_status}'."
        )


class PaymentRequestCannotBeCancelledError(ConflictError):
    error_code = "PAYMENT_REQUEST_CANNOT_BE_CANCELLED"

    def __init__(self) -> None:
        super().__init__("Only pending payment requests can be cancelled.")


class PaymentRequestCannotBeDeletedError(ConflictError):
    error_code = "PAYMENT_REQUEST_CANNOT_BE_DELETED"

    def __init__(self) -> None:
        super().__init__(
            "A payment request that has transactions cannot be deleted."
        )


class PaymentRequestAlreadyPaidError(ConflictError):
    error_code = "PAYMENT_REQUEST_ALREADY_PAID"

    def __init__(self) -> None:
        super().__init__("This payment request has already been paid.")


class PaymentRequestNotPayableError(ConflictError):
    error_code = "PAYMENT_REQUEST_NOT_PAYABLE"

    def __init__(self, current_status: str) -> None:
        super().__init__(
            f"A payment request with status '{current_status}' cannot be paid."
        )


class PaymentRequestInFlightError(ConflictError):
    error_code = "PAYMENT_REQUEST_IN_FLIGHT"

    def __init__(self) -> None:
        super().__init__(
            "This payment request has a payment in progress and cannot be changed."
        )


class PaymentLinkCannotBeSentError(ConflictError):
    error_code = "PAYMENT_LINK_CANNOT_BE_SENT"

    def __init__(self) -> None:
        super().__init__("A payment link can only be sent for pending payment requests.")


class PaymentManualAmountMismatchError(ValidationError):
    error_code = "PAYMENT_MANUAL_AMOUNT_MISMATCH"

    def __init__(self) -> None:
        super().__init__(
            "The received amount must equal the payment request amount."
        )


class PaymentManualMethodInvalidError(ValidationError):
    error_code = "PAYMENT_MANUAL_METHOD_INVALID"

    def __init__(self) -> None:
        super().__init__("Manual payments must use a manual payment method.")


class PaymentRefundNotAllowedError(ConflictError):
    error_code = "PAYMENT_REFUND_NOT_ALLOWED"

    def __init__(self) -> None:
        super().__init__("Only successful payments can be refunded.")


class PaymentRefundAmountExceededError(ValidationError):
    error_code = "PAYMENT_REFUND_AMOUNT_EXCEEDED"

    def __init__(self) -> None:
        super().__init__(
            "The refund amount exceeds the remaining refundable amount."
        )


class PaymentRefundInFlightError(ConflictError):
    error_code = "PAYMENT_REFUND_IN_FLIGHT"

    def __init__(self) -> None:
        super().__init__(
            "Another refund for this payment is still being processed."
        )