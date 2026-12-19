from app.core.errors.base import ConflictError, NotFoundError, ValidationError


class ReviewNotFoundError(NotFoundError):
    error_code = "REVIEW_NOT_FOUND"

    def __init__(self, review_id: str) -> None:
        super().__init__(f"Review '{review_id}' was not found.")


class ReviewAvatarNotFoundError(NotFoundError):
    error_code = "REVIEW_AVATAR_NOT_FOUND"

    def __init__(self, media_asset_id: str) -> None:
        super().__init__(f"Media asset '{media_asset_id}' was not found.")


class ReviewInvalidStatusError(ConflictError):
    error_code = "REVIEW_INVALID_STATUS"

    def __init__(
        self,
        message: str = "The review status does not allow this action.",
    ) -> None:
        super().__init__(message)


class ReviewCannotBeFeaturedError(ConflictError):
    error_code = "REVIEW_CANNOT_BE_FEATURED"

    def __init__(self) -> None:
        super().__init__("Only approved reviews can be featured.")


class ReviewInvalidUpdateError(ValidationError):
    error_code = "REVIEW_INVALID_UPDATE"

    def __init__(self, fields: list[str]) -> None:
        super().__init__(
            f"These fields cannot be updated: {', '.join(sorted(fields))}."
        )


class ReviewInvalidReorderError(ValidationError):
    error_code = "REVIEW_INVALID_REORDER"

    def __init__(
        self,
        message: str = "The review order request is invalid.",
    ) -> None:
        super().__init__(message)


class ReviewInvalidDateRangeError(ValidationError):
    error_code = "REVIEW_INVALID_DATE_RANGE"

    def __init__(self) -> None:
        super().__init__(
            "created_from must be earlier than or equal to created_to."
        )