from app.core.errors.base import ConflictError, NotFoundError


class PublicQuotationAccessTokenNotFoundError(NotFoundError):
    error_code = "PUBLIC_QUOTATION_ACCESS_TOKEN_NOT_FOUND"

    def __init__(self) -> None:
        super().__init__("The quotation access link is invalid or unavailable.")


class PublicQuotationAccessTokenExpiredError(NotFoundError):
    error_code = "PUBLIC_QUOTATION_ACCESS_TOKEN_EXPIRED"

    def __init__(self) -> None:
        super().__init__("The quotation access link has expired.")


class PublicQuotationAccessTokenRevokedError(NotFoundError):
    error_code = "PUBLIC_QUOTATION_ACCESS_TOKEN_REVOKED"

    def __init__(self) -> None:
        super().__init__("The quotation access link has been revoked.")


class PublicQuotationNotAcceptableError(ConflictError):
    error_code = "PUBLIC_QUOTATION_NOT_ACCEPTABLE"

    def __init__(self) -> None:
        super().__init__("This quotation cannot be accepted in its current status.")


class PublicQuotationValidityExpiredError(ConflictError):
    error_code = "PUBLIC_QUOTATION_VALIDITY_EXPIRED"

    def __init__(self) -> None:
        super().__init__("This quotation has expired and cannot be accepted.")


class PublicQuotationAlreadyAcceptedError(ConflictError):
    error_code = "PUBLIC_QUOTATION_ALREADY_ACCEPTED"

    def __init__(self) -> None:
        super().__init__("This quotation has already been accepted.")


class PublicQuotationNotRejectableError(ConflictError):
    error_code = "PUBLIC_QUOTATION_NOT_REJECTABLE"

    def __init__(self) -> None:
        super().__init__("This quotation cannot be rejected in its current status.")


class PublicQuotationAlreadyRejectedError(ConflictError):
    error_code = "PUBLIC_QUOTATION_ALREADY_REJECTED"

    def __init__(self) -> None:
        super().__init__("This quotation has already been rejected.")


class PublicQuotationNotChangeableError(ConflictError):
    error_code = "PUBLIC_QUOTATION_NOT_CHANGEABLE"

    def __init__(self) -> None:
        super().__init__(
            "A change request cannot be submitted for this quotation in its current status."
        )


class PublicQuotationValidityExpiredForChangeRequestError(ConflictError):
    error_code = "PUBLIC_QUOTATION_VALIDITY_EXPIRED_FOR_CHANGE_REQUEST"

    def __init__(self) -> None:
        super().__init__(
            "This quotation has expired and can no longer receive change requests."
        )