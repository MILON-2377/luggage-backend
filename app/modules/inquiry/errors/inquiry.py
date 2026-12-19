import uuid

from app.core.errors.base import ConflictError, NotFoundError, ValidationError


class InquiryNotFoundError(NotFoundError):
    def __init__(self, inquiry_id: uuid.UUID) -> None:
        super().__init__(f"Inquiry '{inquiry_id}' was not found.")


class InquiryInvalidStatusTransitionError(ConflictError):
    def __init__(self, current_status: str, requested_status: str) -> None:
        super().__init__(
            f"Cannot change inquiry status from '{current_status}' "
            f"to '{requested_status}'."
        )


class InquiryAssigneeNotFoundError(NotFoundError):
    def __init__(self, admin_id: uuid.UUID) -> None:
        super().__init__(f"Admin user '{admin_id}' was not found.")


class InquiryAssigneeNotActiveError(ValidationError):
    def __init__(self, admin_id: uuid.UUID) -> None:
        super().__init__(
            f"Admin user '{admin_id}' is not active and cannot be assigned."
        )


class InquiryNotDeletedError(ConflictError):
    def __init__(self, inquiry_id: uuid.UUID) -> None:
        super().__init__(f"Inquiry '{inquiry_id}' is not deleted.")


# Public
class InquiryItemProductNotFoundError(NotFoundError):
    def __init__(self, product_id: uuid.UUID) -> None:
        super().__init__(f"Product '{product_id}' was not found.")


class InquiryItemVariantNotFoundError(NotFoundError):
    def __init__(self, variant_id: uuid.UUID) -> None:
        super().__init__(f"Product variant '{variant_id}' was not found.")


class InquiryItemVariantMismatchError(ValidationError):
    def __init__(self, variant_id: uuid.UUID, product_id: uuid.UUID) -> None:
        super().__init__(
            f"Product variant '{variant_id}' does not belong to product '{product_id}'."
        )


class InquiryItemProductNameRequiredError(ValidationError):
    def __init__(self) -> None:
        super().__init__(
            "A product name is required for items that are not linked to a product."
        )


class InquiryDuplicateAttachmentError(ValidationError):
    def __init__(self) -> None:
        super().__init__("Duplicate attachments are not allowed for an inquiry.")


class InquiryAttachmentNotFoundError(NotFoundError):
    def __init__(self, media_asset_id: uuid.UUID) -> None:
        super().__init__(f"Media asset '{media_asset_id}' was not found.")


class InquiryAttachmentNotReadyError(ValidationError):
    def __init__(self, media_asset_id: uuid.UUID) -> None:
        super().__init__(f"Media asset '{media_asset_id}' is not ready for use.")



class InquiryAttachmentFileNotFoundError(NotFoundError):
    def __init__(self, attachment_id: uuid.UUID) -> None:
        super().__init__(f"Inquiry attachment '{attachment_id}' was not found.")