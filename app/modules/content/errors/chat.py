import uuid

from app.core.errors.base import ConflictError, InternalError, NotFoundError


class ChatConversationNotFoundError(NotFoundError):
    error_code = "CHAT_CONVERSATION_NOT_FOUND"

    def __init__(self, conversation_id: uuid.UUID) -> None:
        super().__init__(f"Conversation '{conversation_id}' was not found.")


class ChatConversationLimitReachedError(ConflictError):
    error_code = "CHAT_CONVERSATION_LIMIT_REACHED"

    def __init__(self) -> None:
        super().__init__(
            "This conversation has reached its message limit. "
            "Please start a new conversation."
        )


class ChatUnavailableError(InternalError):
    error_code = "CHAT_UNAVAILABLE"

    def __init__(self) -> None:
        super().__init__("The chat assistant is temporarily unavailable.")




class ChatMessageNotFoundError(NotFoundError):
    error_code = "CHAT_MESSAGE_NOT_FOUND"

    def __init__(self, message_id: uuid.UUID) -> None:
        super().__init__(f"Message '{message_id}' was not found.")


class ChatFeedbackNotAllowedError(ConflictError):
    error_code = "CHAT_FEEDBACK_NOT_ALLOWED"

    def __init__(self) -> None:
        super().__init__("Feedback can only be given on assistant answers.")