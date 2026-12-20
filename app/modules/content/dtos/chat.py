import uuid
from dataclasses import dataclass
from enum import StrEnum

from app.modules.content.enums import ChatFeedback, Language


@dataclass(frozen=True, slots=True)
class ChatCommand:
    message: str
    conversation_id: uuid.UUID | None
    language: Language | None
    ip_address: str | None
    user_agent: str | None


@dataclass(frozen=True, slots=True)
class ChatResult:
    conversation_id: uuid.UUID
    message_id: uuid.UUID
    answer: str

class ChatStreamEventType(StrEnum):
    TEXT_DELTA = "text_delta"
    DONE = "done"


@dataclass(frozen=True, slots=True)
class ChatStreamEvent:
    type: ChatStreamEventType
    text: str = ""
    result: ChatResult | None = None

@dataclass(frozen=True, slots=True)
class SubmitChatFeedbackCommand:
    conversation_id: uuid.UUID
    message_id: uuid.UUID
    feedback: ChatFeedback