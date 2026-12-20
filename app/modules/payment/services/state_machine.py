from app.modules.payment.enums import (
    PaymentRefundStatus,
    PaymentRequestStatus,
    PaymentTransactionStatus,
)

PAYMENT_REQUEST_STATUS_TRANSITIONS: dict[
    PaymentRequestStatus, frozenset[PaymentRequestStatus]
] = {
    PaymentRequestStatus.PENDING: frozenset(
        {
            PaymentRequestStatus.PROCESSING,
            PaymentRequestStatus.PAID,
            PaymentRequestStatus.CANCELLED,
            PaymentRequestStatus.EXPIRED,
        }
    ),
    PaymentRequestStatus.PROCESSING: frozenset(
        {
            PaymentRequestStatus.PENDING,
            PaymentRequestStatus.PAID,
            PaymentRequestStatus.FAILED,
            PaymentRequestStatus.EXPIRED,
        }
    ),
    PaymentRequestStatus.FAILED: frozenset(
        {
            PaymentRequestStatus.PENDING,
            PaymentRequestStatus.CANCELLED,
            PaymentRequestStatus.EXPIRED,
        }
    ),
    PaymentRequestStatus.PAID: frozenset(
        {
            PaymentRequestStatus.PARTIALLY_REFUNDED,
            PaymentRequestStatus.REFUNDED,
        }
    ),
    PaymentRequestStatus.PARTIALLY_REFUNDED: frozenset(
        {
            PaymentRequestStatus.REFUNDED,
        }
    ),
    PaymentRequestStatus.CANCELLED: frozenset(),
    PaymentRequestStatus.EXPIRED: frozenset(),
    PaymentRequestStatus.REFUNDED: frozenset(),
}

PAYMENT_TRANSACTION_STATUS_TRANSITIONS: dict[
    PaymentTransactionStatus, frozenset[PaymentTransactionStatus]
] = {
    PaymentTransactionStatus.PENDING: frozenset(
        {
            PaymentTransactionStatus.PROCESSING,
            PaymentTransactionStatus.SUCCEEDED,
            PaymentTransactionStatus.FAILED,
            PaymentTransactionStatus.CANCELLED,
        }
    ),
    PaymentTransactionStatus.PROCESSING: frozenset(
        {
            PaymentTransactionStatus.SUCCEEDED,
            PaymentTransactionStatus.FAILED,
            PaymentTransactionStatus.CANCELLED,
        }
    ),
    PaymentTransactionStatus.SUCCEEDED: frozenset(
        {
            PaymentTransactionStatus.PARTIALLY_REFUNDED,
            PaymentTransactionStatus.REFUNDED,
        }
    ),
    PaymentTransactionStatus.PARTIALLY_REFUNDED: frozenset(
        {
            PaymentTransactionStatus.REFUNDED,
        }
    ),
    PaymentTransactionStatus.FAILED: frozenset(),
    PaymentTransactionStatus.CANCELLED: frozenset(),
    PaymentTransactionStatus.REFUNDED: frozenset(),
}

PAYMENT_REFUND_STATUS_TRANSITIONS: dict[
    PaymentRefundStatus, frozenset[PaymentRefundStatus]
] = {
    PaymentRefundStatus.PENDING: frozenset(
        {
            PaymentRefundStatus.PROCESSING,
            PaymentRefundStatus.SUCCEEDED,
            PaymentRefundStatus.FAILED,
        }
    ),
    PaymentRefundStatus.PROCESSING: frozenset(
        {
            PaymentRefundStatus.SUCCEEDED,
            PaymentRefundStatus.FAILED,
        }
    ),
    PaymentRefundStatus.SUCCEEDED: frozenset(),
    PaymentRefundStatus.FAILED: frozenset(),
}

# Request statuses that count against the quotation total.
CAPACITY_REQUEST_STATUSES = frozenset(
    {
        PaymentRequestStatus.PENDING,
        PaymentRequestStatus.PROCESSING,
        PaymentRequestStatus.FAILED,
        PaymentRequestStatus.PAID,
        PaymentRequestStatus.PARTIALLY_REFUNDED,
    }
)

PAYABLE_REQUEST_STATUSES = frozenset({PaymentRequestStatus.PENDING})

PAID_REQUEST_STATUSES = frozenset(
    {
        PaymentRequestStatus.PAID,
        PaymentRequestStatus.PARTIALLY_REFUNDED,
        PaymentRequestStatus.REFUNDED,
    }
)

TERMINAL_REQUEST_STATUSES = frozenset(
    {
        PaymentRequestStatus.CANCELLED,
        PaymentRequestStatus.EXPIRED,
        PaymentRequestStatus.REFUNDED,
    }
)

IN_FLIGHT_TRANSACTION_STATUSES = frozenset(
    {
        PaymentTransactionStatus.PENDING,
        PaymentTransactionStatus.PROCESSING,
    }
)

REFUNDABLE_TRANSACTION_STATUSES = frozenset(
    {
        PaymentTransactionStatus.SUCCEEDED,
        PaymentTransactionStatus.PARTIALLY_REFUNDED,
    }
)

IN_FLIGHT_REFUND_STATUSES = frozenset(
    {
        PaymentRefundStatus.PENDING,
        PaymentRefundStatus.PROCESSING,
    }
)


def can_transition_request(
    current: PaymentRequestStatus,
    requested: PaymentRequestStatus,
) -> bool:
    return requested in PAYMENT_REQUEST_STATUS_TRANSITIONS.get(current, frozenset())


def can_transition_transaction(
    current: PaymentTransactionStatus,
    requested: PaymentTransactionStatus,
) -> bool:
    return requested in PAYMENT_TRANSACTION_STATUS_TRANSITIONS.get(
        current,
        frozenset(),
    )


def can_transition_refund(
    current: PaymentRefundStatus,
    requested: PaymentRefundStatus,
) -> bool:
    return requested in PAYMENT_REFUND_STATUS_TRANSITIONS.get(current, frozenset())