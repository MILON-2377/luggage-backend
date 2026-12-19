from app.core.errors.base import ConflictError, NotFoundError


class FaqNotFoundError(NotFoundError):
    error_code = "FAQ_NOT_FOUND"

    def __init__(self, faq_id: str) -> None:
        super().__init__(f"FAQ '{faq_id}' was not found.")


class FaqNotDeletedError(ConflictError):
    error_code = "FAQ_NOT_DELETED"

    def __init__(self, faq_id: str) -> None:
        super().__init__(f"FAQ '{faq_id}' is not deleted.")