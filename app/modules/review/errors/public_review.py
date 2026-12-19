from app.core.errors.base import ConflictError


class ReviewRateLimitExceededError(ConflictError):
    error_code = "REVIEW_RATE_LIMIT_EXCEEDED"

    def __init__(self) -> None:
        super().__init__(
            "Too many review submissions. Please try again later."
        )