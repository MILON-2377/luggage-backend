import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response, status

from app.core.contracts.database.unit_of_work import AbstractUnitOfWork
from app.core.database.dependencies import get_uow
from app.core.rate_limit.dependencies import rate_limit
from app.core.rate_limit.policies import RateLimitPolicyName
from app.modules.content.contracts.services.chat import AbstractChatService
from app.modules.content.dependencies.chat import get_chat_service
from app.modules.content.dtos.chat import ChatCommand, SubmitChatFeedbackCommand
from app.modules.content.schemas.chat import (
    ChatFeedbackRequest,
    ChatRequest,
    ChatResponse,
)

MAX_USER_AGENT_LENGTH = 500

router = APIRouter(prefix="/chat")


@router.post(
    "",
    response_model=ChatResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[
        Depends(rate_limit(RateLimitPolicyName.CHATBOT)),
    ],
)
async def chat(
    payload: ChatRequest,
    request: Request,
    response: Response,
    service: Annotated[AbstractChatService, Depends(get_chat_service)],
    uow: Annotated[AbstractUnitOfWork, Depends(get_uow)],
) -> ChatResponse:
    user_agent = request.headers.get("user-agent")

    result = await service.chat(
        ChatCommand(
            message=payload.message,
            conversation_id=payload.conversation_id,
            language=payload.language,
            ip_address=request.client.host if request.client else None,
            user_agent=user_agent[:MAX_USER_AGENT_LENGTH] if user_agent else None,
        )
    )

    await uow.commit()

    response.headers["Cache-Control"] = "no-store"

    return ChatResponse.model_validate(result)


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
    uow: Annotated[AbstractUnitOfWork, Depends(get_uow)],
) -> Response:
    await service.submit_feedback(
        SubmitChatFeedbackCommand(
            conversation_id=conversation_id,
            message_id=message_id,
            feedback=payload.feedback,
        )
    )

    await uow.commit()

    return Response(status_code=status.HTTP_204_NO_CONTENT)
