import logging
from collections.abc import AsyncGenerator, Callable
from contextlib import AbstractAsyncContextManager
from datetime import UTC, datetime, timedelta
from ipaddress import IPv4Address, IPv6Address, ip_address
from typing import Any

from app.core.config import Settings
from app.core.contracts.database.unit_of_work import AbstractUnitOfWork
from app.core.contracts.generators.id_generator import AbstractIDGenerator
from app.core.contracts.llm.client import (
    AbstractLLMClient,
    LLMMessage,
    LLMResponse,
    LLMRole,
    LLMStreamEventType,
)
from app.core.contracts.llm.errors import LLMError
from app.modules.content.contracts.repositories.chat import AbstractChatRepository
from app.modules.content.contracts.repositories.faq import AbstractFaqRepository
from app.modules.content.contracts.repositories.product_knowledge import (
    AbstractProductKnowledgeRepository,
)
from app.modules.content.contracts.services.chat import AbstractChatService
from app.modules.content.dtos.chat import (
    ChatCommand,
    ChatResult,
    ChatStreamEvent,
    ChatStreamEventType,
    SubmitChatFeedbackCommand,
)
from app.modules.content.enums import ChatMessageRole
from app.modules.content.errors.chat import (
    ChatConversationLimitReachedError,
    ChatConversationNotFoundError,
    ChatFeedbackNotAllowedError,
    ChatMessageNotFoundError,
    ChatUnavailableError,
)
from app.modules.content.models.chat_conversation import ChatConversation
from app.modules.content.models.chat_message import ChatMessage
from app.modules.content.services.chat_prompt import build_system_prompt
from app.modules.content.services.chat_tools import (
    TOOL_DEFINITIONS,
    ChatToolExecutor,
)

logger = logging.getLogger(__name__)

UnitOfWorkFactory = Callable[[], AbstractAsyncContextManager[AbstractUnitOfWork]]


def _parse_ip_address(value: str | None) -> IPv4Address | IPv6Address | None:
    if value is None:
        return None
    try:
        return ip_address(value.strip())
    except ValueError:
        return None


class ChatService(AbstractChatService):
    def __init__(
        self,
        uow_factory: UnitOfWorkFactory,
        id_generator: AbstractIDGenerator,
        llm_client: AbstractLLMClient,
        settings: Settings,
    ) -> None:
        self.uow_factory = uow_factory
        self.id_generator = id_generator
        self.llm_client = llm_client
        self.settings = settings

    async def stream_chat(
        self,
        command: ChatCommand,
    ) -> AsyncGenerator[ChatStreamEvent, None]:
        if not self.settings.CHATBOT_ENABLED:
            raise ChatUnavailableError()

        messages = await self._prepare_messages(command)

        answer_parts: list[str] = []
        prompt_tokens = 0
        completion_tokens = 0
        tool_log: list[dict[str, Any]] = []
        final_response: LLMResponse | None = None
        max_rounds = self.settings.CHATBOT_MAX_TOOL_ROUNDS

        for round_number in range(max_rounds + 1):
            tools = TOOL_DEFINITIONS if round_number < max_rounds else ()
            round_response: LLMResponse | None = None

            try:
                async for event in self.llm_client.stream(
                    messages=messages,
                    tools=tools,
                ):
                    if event.type == LLMStreamEventType.TEXT_DELTA:
                        answer_parts.append(event.text)
                        yield ChatStreamEvent(
                            type=ChatStreamEventType.TEXT_DELTA,
                            text=event.text,
                        )
                    elif event.type == LLMStreamEventType.COMPLETED:
                        round_response = event.response
            except LLMError as exc:
                logger.warning("Chat generation failed: %s", exc.message)
                raise ChatUnavailableError() from exc

            if round_response is None:
                logger.warning("Chat stream ended without a completion event.")
                raise ChatUnavailableError()

            prompt_tokens += round_response.usage.prompt_tokens
            completion_tokens += round_response.usage.completion_tokens
            final_response = round_response

            if not round_response.tool_calls or round_number >= max_rounds:
                break

            if round_response.content:
                answer_parts.append("\n\n")
                yield ChatStreamEvent(
                    type=ChatStreamEventType.TEXT_DELTA,
                    text="\n\n",
                )

            messages.append(
                LLMMessage(
                    role=LLMRole.ASSISTANT,
                    content=round_response.content,
                    tool_calls=round_response.tool_calls,
                )
            )

            for call in round_response.tool_calls:
                result = await self._run_tool(call.name, call.arguments)
                tool_log.append({"name": call.name, "arguments": call.arguments})
                messages.append(
                    LLMMessage(
                        role=LLMRole.TOOL,
                        content=result,
                        tool_call_id=call.id,
                    )
                )

        answer = "".join(answer_parts).strip()

        if final_response is None or not answer:
            logger.warning("Chat generation returned no answer.")
            raise ChatUnavailableError()

        result = await self._persist(
            command=command,
            answer=answer,
            response=final_response,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            tool_log=tool_log,
        )

        yield ChatStreamEvent(type=ChatStreamEventType.DONE, result=result)

    async def submit_feedback(
        self,
        command: SubmitChatFeedbackCommand,
    ) -> None:
        async with self.uow_factory() as uow:
            chat_repository = uow.get_repository(AbstractChatRepository)

            message = await chat_repository.get_message_for_update(
                command.conversation_id,
                command.message_id,
            )
            if message is None:
                raise ChatMessageNotFoundError(command.message_id)

            if message.role != ChatMessageRole.ASSISTANT:
                raise ChatFeedbackNotAllowedError()

            message.feedback = command.feedback
            message.feedback_at = datetime.now(UTC)

            await uow.commit()

    async def _prepare_messages(
        self,
        command: ChatCommand,
    ) -> list[LLMMessage]:
        async with self.uow_factory() as uow:
            chat_repository = uow.get_repository(AbstractChatRepository)
            faq_repository = uow.get_repository(AbstractFaqRepository)

            daily_limit = self.settings.CHATBOT_DAILY_TOKEN_LIMIT
            if daily_limit > 0:
                used = await chat_repository.get_token_usage_since(
                    datetime.now(UTC) - timedelta(days=1),
                )
                if used >= daily_limit:
                    logger.warning("Chat daily token limit reached: %d", used)
                    raise ChatUnavailableError()

            history: list[LLMMessage] = []

            if command.conversation_id is not None:
                conversation = await chat_repository.get_conversation(
                    command.conversation_id,
                )
                if conversation is None:
                    raise ChatConversationNotFoundError(command.conversation_id)

                if (
                    conversation.message_count
                    >= self.settings.CHATBOT_MAX_MESSAGES_PER_CONVERSATION
                ):
                    raise ChatConversationLimitReachedError()

                recent = await chat_repository.list_recent_messages(
                    conversation.id,
                    self.settings.CHATBOT_HISTORY_MESSAGES,
                )
                history = [
                    LLMMessage(
                        role=LLMRole(message.role.value),
                        content=message.content,
                    )
                    for message in recent
                ]

            faqs = await faq_repository.list_published()
            system_prompt = build_system_prompt(
                company_name=self.settings.CHATBOT_COMPANY_NAME,
                faqs=faqs,
                expose_prices=self.settings.CHATBOT_EXPOSE_PRICES,
                max_faq_chars=self.settings.CHATBOT_FAQ_PROMPT_MAX_CHARS,
            )

        return [
            LLMMessage(role=LLMRole.SYSTEM, content=system_prompt),
            *history,
            LLMMessage(role=LLMRole.USER, content=command.message),
        ]

    async def _run_tool(
        self,
        name: str,
        arguments: dict[str, Any],
    ) -> str:
        try:
            async with self.uow_factory() as uow:
                repository = uow.get_repository(AbstractProductKnowledgeRepository)
                executor = ChatToolExecutor(
                    repository,
                    expose_prices=self.settings.CHATBOT_EXPOSE_PRICES,
                )
                return await executor.execute(name, arguments)
        except Exception:
            logger.exception("Chat tool '%s' failed.", name)
            return '{"error": "The product lookup is temporarily unavailable."}'

    async def _persist(
        self,
        *,
        command: ChatCommand,
        answer: str,
        response: LLMResponse,
        prompt_tokens: int,
        completion_tokens: int,
        tool_log: list[dict[str, Any]],
    ) -> ChatResult:
        now = datetime.now(UTC)

        async with self.uow_factory() as uow:
            chat_repository = uow.get_repository(AbstractChatRepository)

            if command.conversation_id is None:
                conversation = ChatConversation(
                    id=self.id_generator.generate(),
                    language=command.language,
                    ip_address=_parse_ip_address(command.ip_address),
                    user_agent=command.user_agent,
                    message_count=0,
                    last_message_at=now,
                )
                chat_repository.create_conversation(conversation)
                await uow.flush()
            else:
                locked = await chat_repository.get_conversation_for_update(
                    command.conversation_id,
                )
                if locked is None:
                    raise ChatConversationNotFoundError(command.conversation_id)

                if (
                    locked.message_count
                    >= self.settings.CHATBOT_MAX_MESSAGES_PER_CONVERSATION
                ):
                    raise ChatConversationLimitReachedError()

                conversation = locked

                if command.language is not None:
                    conversation.language = command.language

            conversation_id = conversation.id
            position = conversation.message_count
            assistant_id = self.id_generator.generate()

            chat_repository.add_message(
                ChatMessage(
                    id=self.id_generator.generate(),
                    conversation_id=conversation_id,
                    position=position + 1,
                    role=ChatMessageRole.USER,
                    content=command.message,
                )
            )
            chat_repository.add_message(
                ChatMessage(
                    id=assistant_id,
                    conversation_id=conversation_id,
                    position=position + 2,
                    role=ChatMessageRole.ASSISTANT,
                    content=answer,
                    provider=response.provider,
                    model=response.model,
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    tool_calls=tool_log or None,
                )
            )

            conversation.message_count = position + 2
            conversation.last_message_at = now
            conversation.updated_at = now

            await uow.commit()

        return ChatResult(
            conversation_id=conversation_id,
            message_id=assistant_id,
            answer=answer,
        )