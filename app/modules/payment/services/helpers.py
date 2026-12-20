import secrets
import uuid

PAYMENT_NUMBER_PREFIX = "PAY"
TRANSACTION_NUMBER_PREFIX = "TXN"
REFUND_NUMBER_PREFIX = "RFD"

REFERENCE_LENGTH = 12
REFERENCE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def format_payment_number(year: int, sequence: int) -> str:
    return f"{PAYMENT_NUMBER_PREFIX}-{year}-{sequence:06d}"


def _generate_reference(prefix: str) -> str:
    suffix = "".join(secrets.choice(REFERENCE_ALPHABET) for _ in range(REFERENCE_LENGTH))
    return f"{prefix}-{suffix}"


def generate_transaction_number() -> str:
    return _generate_reference(TRANSACTION_NUMBER_PREFIX)


def generate_refund_number() -> str:
    return _generate_reference(REFUND_NUMBER_PREFIX)


def generate_idempotency_key(scope: str) -> str:
    return f"{scope}:{uuid.uuid4().hex}"