import uuid

from pydantic import BaseModel, ConfigDict, Field

from app.core.config import settings
from app.modules.content.enums import ChatFeedback, Language


class ChatRequest(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        str_strip_whitespace=True,
    )

    message: str = Field(min_length=1, max_length=settings.CHATBOT_MAX_MESSAGE_LENGTH)
    conversation_id: uuid.UUID | None = None
    language: Language | None = None


class ChatResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)

    conversation_id: uuid.UUID
    message_id: uuid.UUID
    answer: str


class ChatFeedbackRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    feedback: ChatFeedback