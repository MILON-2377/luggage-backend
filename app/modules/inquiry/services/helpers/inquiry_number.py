import secrets

INQUIRY_NUMBER_PREFIX = "INQ"
INQUIRY_NUMBER_LENGTH = 8
INQUIRY_NUMBER_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def generate_inquiry_number() -> str:
    suffix = "".join(
        secrets.choice(INQUIRY_NUMBER_ALPHABET) for _ in range(INQUIRY_NUMBER_LENGTH)
    )
    return f"{INQUIRY_NUMBER_PREFIX}-{suffix}"