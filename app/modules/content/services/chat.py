import logging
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
        uow: AbstractUnitOfWork,
        id_generator: AbstractIDGenerator,
        llm_client: AbstractLLMClient,
        settings: Settings,
    ) -> None:
        self.uow = uow
        self.id_generator = id_generator
        self.llm_client = llm_client
        self.settings = settings

    async def chat(
        self,
        command: ChatCommand,
    ) -> ChatResult:
        if not self.settings.CHATBOT_ENABLED:
            raise ChatUnavailableError()

        chat_repository = self.uow.get_repository(AbstractChatRepository)
        faq_repository = self.uow.get_repository(AbstractFaqRepository)
        knowledge_repository = self.uow.get_repository(
            AbstractProductKnowledgeRepository,
        )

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
                LLMMessage(role=LLMRole(message.role.value), content=message.content)
                for message in recent
            ]

        faqs = await faq_repository.list_published()
        system_prompt = build_system_prompt(
            company_name=self.settings.CHATBOT_COMPANY_NAME,
            faqs=faqs,
            expose_prices=self.settings.CHATBOT_EXPOSE_PRICES,
            max_faq_chars=self.settings.CHATBOT_FAQ_PROMPT_MAX_CHARS,
        )

        executor = ChatToolExecutor(
            knowledge_repository,
            expose_prices=self.settings.CHATBOT_EXPOSE_PRICES,
        )

        messages: list[LLMMessage] = [
            LLMMessage(role=LLMRole.SYSTEM, content=system_prompt),
            *history,
            LLMMessage(role=LLMRole.USER, content=command.message),
        ]

        # Release the database connection before the slow model calls.
        await self.uow.commit()

        prompt_tokens = 0
        completion_tokens = 0
        tool_log: list[dict[str, Any]] = []
        response: LLMResponse | None = None
        max_rounds = self.settings.CHATBOT_MAX_TOOL_ROUNDS

        for round_number in range(max_rounds + 1):
            tools = TOOL_DEFINITIONS if round_number < max_rounds else ()

            try:
                response = await self.llm_client.generate(
                    messages=messages,
                    tools=tools,
                )
            except LLMError as exc:
                logger.warning("Chat generation failed: %s", exc.message)
                raise ChatUnavailableError() from exc

            prompt_tokens += response.usage.prompt_tokens
            completion_tokens += response.usage.completion_tokens

            if not response.tool_calls or round_number >= max_rounds:
                break

            messages.append(
                LLMMessage(
                    role=LLMRole.ASSISTANT,
                    content=response.content,
                    tool_calls=response.tool_calls,
                )
            )

            for call in response.tool_calls:
                result = await executor.execute(call.name, call.arguments)
                tool_log.append({"name": call.name, "arguments": call.arguments})
                messages.append(
                    LLMMessage(
                        role=LLMRole.TOOL,
                        content=result,
                        tool_call_id=call.id,
                    )
                )

            # Release the connection used by the tool queries.
            await self.uow.commit()

        if response is None or not response.content:
            logger.warning("Chat generation returned no answer.")
            raise ChatUnavailableError()

        answer = response.content
        now = datetime.now(UTC)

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
            await self.uow.flush()
        else:
            locked = await chat_repository.get_conversation_for_update(
                command.conversation_id,
            )
            if locked is None:
                raise ChatConversationNotFoundError(command.conversation_id)
            conversation = locked

            if command.language is not None:
                conversation.language = command.language

        position = conversation.message_count

        assistant_message = ChatMessage(
            id=self.id_generator.generate(),
            conversation_id=conversation.id,
            position=position + 2,
            role=ChatMessageRole.ASSISTANT,
            content=answer,
            provider=response.provider,
            model=response.model,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            tool_calls=tool_log or None,
        )

        chat_repository.add_message(
            ChatMessage(
                id=self.id_generator.generate(),
                conversation_id=conversation.id,
                position=position + 1,
                role=ChatMessageRole.USER,
                content=command.message,
            )
        )
        chat_repository.add_message(assistant_message)

        conversation.message_count = position + 2
        conversation.last_message_at = now
        conversation.updated_at = now

        await self.uow.flush()

        return ChatResult(
            conversation_id=conversation.id,
            message_id=assistant_message.id,
            answer=answer,
        )

    async def submit_feedback(
        self,
        command: SubmitChatFeedbackCommand,
    ) -> None:
        chat_repository = self.uow.get_repository(AbstractChatRepository)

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

        await self.uow.flush()
