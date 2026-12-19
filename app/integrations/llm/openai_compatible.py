import json
from collections.abc import Sequence
from typing import Any

import openai
from openai import AsyncOpenAI

from app.core.contracts.llm.client import (
    AbstractLLMClient,
    LLMFinishReason,
    LLMMessage,
    LLMResponse,
    LLMRole,
    LLMToolCall,
    LLMToolDefinition,
    LLMUsage,
)
from app.core.contracts.llm.errors import (
    LLMInvalidResponseError,
    LLMProviderError,
    LLMRateLimitError,
    LLMTimeoutError,
)

_FINISH_REASONS = {
    "stop": LLMFinishReason.STOP,
    "tool_calls": LLMFinishReason.TOOL_CALLS,
    "length": LLMFinishReason.LENGTH,
    "content_filter": LLMFinishReason.CONTENT_FILTER,
}


class OpenAICompatibleLLMClient(AbstractLLMClient):
    def __init__(
        self,
        *,
        provider_name: str,
        api_key: str,
        base_url: str,
        model: str,
        timeout: float,
        max_retries: int,
        default_temperature: float,
        default_max_output_tokens: int,
    ) -> None:
        self._provider_name = provider_name
        self._model = model
        self._default_temperature = default_temperature
        self._default_max_output_tokens = default_max_output_tokens
        self._client = AsyncOpenAI(
            api_key=api_key,
            base_url=base_url,
            timeout=timeout,
            max_retries=max_retries,
        )

    @property
    def provider(self) -> str:
        return self._provider_name

    @property
    def model(self) -> str:
        return self._model

    async def close(self) -> None:
        await self._client.close()

    async def generate(
        self,
        *,
        messages: Sequence[LLMMessage],
        tools: Sequence[LLMToolDefinition] = (),
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> LLMResponse:
        payload: dict[str, Any] = {
            "model": self._model,
            "messages": [self._to_wire_message(message) for message in messages],
            "temperature": (
                temperature if temperature is not None else self._default_temperature
            ),
            "max_tokens": (
                max_output_tokens
                if max_output_tokens is not None
                else self._default_max_output_tokens
            ),
        }

        if tools:
            payload["tools"] = [self._to_wire_tool(tool) for tool in tools]
            payload["tool_choice"] = "auto"

        try:
            completion = await self._client.chat.completions.create(**payload)
        except openai.APITimeoutError as exc:
            raise LLMTimeoutError("The language model request timed out.") from exc
        except openai.RateLimitError as exc:
            raise LLMRateLimitError("The language model rate limit was hit.") from exc
        except openai.APIConnectionError as exc:
            raise LLMProviderError("Could not reach the language model.") from exc
        except openai.APIStatusError as exc:
            raise LLMProviderError(
                "The language model returned an error.",
                status_code=exc.status_code,
            ) from exc

        return self._parse_completion(completion)

    def _parse_completion(self, completion: Any) -> LLMResponse:
        if not completion.choices:
            raise LLMInvalidResponseError("The language model returned no choices.")

        choice = completion.choices[0]
        message = choice.message

        tool_calls: list[LLMToolCall] = []
        for call in message.tool_calls or []:
            if getattr(call, "type", "function") != "function":
                continue

            try:
                arguments = json.loads(call.function.arguments or "{}")
            except json.JSONDecodeError as exc:
                raise LLMInvalidResponseError(
                    "The language model returned invalid tool arguments."
                ) from exc

            if not isinstance(arguments, dict):
                raise LLMInvalidResponseError(
                    "The language model returned invalid tool arguments."
                )

            tool_calls.append(
                LLMToolCall(
                    id=call.id,
                    name=call.function.name,
                    arguments=arguments,
                )
            )

        usage = completion.usage
        content = message.content.strip() if message.content else None

        return LLMResponse(
            content=content or None,
            tool_calls=tuple(tool_calls),
            finish_reason=_FINISH_REASONS.get(
                choice.finish_reason or "",
                LLMFinishReason.OTHER,
            ),
            usage=LLMUsage(
                prompt_tokens=usage.prompt_tokens if usage else 0,
                completion_tokens=usage.completion_tokens if usage else 0,
                total_tokens=usage.total_tokens if usage else 0,
            ),
            provider=self._provider_name,
            model=completion.model or self._model,
        )

    @staticmethod
    def _to_wire_message(message: LLMMessage) -> dict[str, Any]:
        if message.role == LLMRole.TOOL:
            return {
                "role": "tool",
                "tool_call_id": message.tool_call_id,
                "content": message.content or "",
            }

        if message.role == LLMRole.ASSISTANT and message.tool_calls:
            return {
                "role": "assistant",
                "content": message.content,
                "tool_calls": [
                    {
                        "id": call.id,
                        "type": "function",
                        "function": {
                            "name": call.name,
                            "arguments": json.dumps(
                                call.arguments,
                                ensure_ascii=False,
                            ),
                        },
                    }
                    for call in message.tool_calls
                ],
            }

        return {
            "role": message.role.value,
            "content": message.content or "",
        }

    @staticmethod
    def _to_wire_tool(tool: LLMToolDefinition) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": tool.name,
                "description": tool.description,
                "parameters": tool.parameters,
            },
        }