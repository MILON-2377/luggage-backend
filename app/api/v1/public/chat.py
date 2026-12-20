import json
import logging
import uuid
from collections.abc import AsyncIterator
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request, Response, status
from fastapi.responses import StreamingResponse

from app.core.rate_limit.dependencies import rate_limit
from app.core.rate_limit.policies import RateLimitPolicyName
from app.modules.content.contracts.services.chat import AbstractChatService
from app.modules.content.dependencies.chat import get_chat_service
from app.modules.content.dtos.chat import (
    ChatCommand,
    ChatStreamEvent,
    ChatStreamEventType,
    SubmitChatFeedbackCommand,
)
from app.modules.content.errors.chat import ChatUnavailableError
from app.modules.content.schemas.chat import ChatFeedbackRequest, ChatRequest

logger = logging.getLogger(__name__)

MAX_USER_AGENT_LENGTH = 500

router = APIRouter(prefix="/chat")


def _sse(event: str, data: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def _encode(event: ChatStreamEvent) -> str:
    if event.type == ChatStreamEventType.TEXT_DELTA:
        return _sse("delta", {"text": event.text})

    if event.result is None:
        raise ChatUnavailableError()

    return _sse(
        "done",
        {
            "conversation_id": str(event.result.conversation_id),
            "message_id": str(event.result.message_id),
        },
    )


@router.post(
    "",
    response_class=StreamingResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[
        Depends(rate_limit(RateLimitPolicyName.CHATBOT)),
    ],
)
async def chat(
    payload: ChatRequest,
    request: Request,
    service: Annotated[AbstractChatService, Depends(get_chat_service)],
) -> StreamingResponse:
    user_agent = request.headers.get("user-agent")

    stream = service.stream_chat(
        ChatCommand(
            message=payload.message,
            conversation_id=payload.conversation_id,
            language=payload.language,
            ip_address=request.client.host if request.client else None,
            user_agent=user_agent[:MAX_USER_AGENT_LENGTH] if user_agent else None,
        )
    )

    try:
        first = await anext(stream)
    except StopAsyncIteration:
        raise ChatUnavailableError() from None

    async def event_source() -> AsyncIterator[str]:
        try:
            yield _encode(first)
            async for event in stream:
                yield _encode(event)
        except Exception:
            logger.exception("Chat stream failed.")
            yield _sse(
                "error",
                {
                    "code": "CHAT_UNAVAILABLE",
                    "message": "The chat assistant is temporarily unavailable.",
                },
            )
        finally:
            await stream.aclose()

    return StreamingResponse(
        event_source(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-store",
            "X-Accel-Buffering": "no",
        },
    )


@router.post(
    "/conversations/{conversation_id}/messages/{message_id}/feedback",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[
        Depends(rate_limit(RateLimitPolicyName.PUBLIC_API)),
    ],
)
async def submit_chat_feedback(
    conversation_id: uuid.UUID,
    message_id: uuid.UUID,
    payload: ChatFeedbackRequest,
    service: Annotated[AbstractChatService, Depends(get_chat_service)],
) -> Response:
    await service.submit_feedback(
        SubmitChatFeedbackCommand(
            conversation_id=conversation_id,
            message_id=message_id,
            feedback=payload.feedback,
        )
    )

    return Response(status_code=status.HTTP_204_NO_CONTENT)
