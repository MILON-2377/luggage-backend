import json
from collections.abc import AsyncIterator, Sequence
from typing import Any

import openai
from openai import AsyncOpenAI

from app.core.contracts.llm.client import (
    AbstractLLMClient,
    LLMFinishReason,
    LLMMessage,
    LLMResponse,
    LLMRole,
    LLMStreamEvent,
    LLMStreamEventType,
    LLMToolCall,
    LLMToolDefinition,
    LLMUsage,
)
from app.core.contracts.llm.errors import (
    LLMError,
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

    def _build_payload(
        self,
        *,
        messages: Sequence[LLMMessage],
        tools: Sequence[LLMToolDefinition],
        temperature: float | None,
        max_output_tokens: int | None,
    ) -> dict[str, Any]:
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

        return payload

    @staticmethod
    def _translate_error(exc: openai.APIError) -> LLMError:
        if isinstance(exc, openai.APITimeoutError):
            return LLMTimeoutError("The language model request timed out.")
        if isinstance(exc, openai.RateLimitError):
            return LLMRateLimitError("The language model rate limit was hit.")
        if isinstance(exc, openai.APIConnectionError):
            return LLMProviderError("Could not reach the language model.")
        if isinstance(exc, openai.APIStatusError):
            return LLMProviderError(
                "The language model returned an error.",
                status_code=exc.status_code,
            )
        return LLMProviderError("The language model returned an error.")

    async def generate(
        self,
        *,
        messages: Sequence[LLMMessage],
        tools: Sequence[LLMToolDefinition] = (),
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> LLMResponse:
        payload = self._build_payload(
            messages=messages,
            tools=tools,
            temperature=temperature,
            max_output_tokens=max_output_tokens,
        )

        try:
            completion = await self._client.chat.completions.create(**payload)
        except openai.APIError as exc:
            raise self._translate_error(exc) from exc

        return self._parse_completion(completion)

    async def stream(
        self,
        *,
        messages: Sequence[LLMMessage],
        tools: Sequence[LLMToolDefinition] = (),
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> AsyncIterator[LLMStreamEvent]:
        payload = self._build_payload(
            messages=messages,
            tools=tools,
            temperature=temperature,
            max_output_tokens=max_output_tokens,
        )
        payload["stream"] = True
        payload["stream_options"] = {"include_usage": True}

        parts: list[str] = []
        pending: dict[int, dict[str, str]] = {}
        finish_reason = ""
        usage: Any = None
        model_name = self._model

        try:
            response_stream = await self._client.chat.completions.create(**payload)

            async with response_stream:
                async for chunk in response_stream:
                    if chunk.model:
                        model_name = chunk.model

                    if chunk.usage is not None:
                        usage = chunk.usage

                    if not chunk.choices:
                        continue

                    choice = chunk.choices[0]
                    delta = choice.delta

                    if delta.content:
                        parts.append(delta.content)
                        yield LLMStreamEvent(
                            type=LLMStreamEventType.TEXT_DELTA,
                            text=delta.content,
                        )

                    for fragment in delta.tool_calls or []:
                        slot = pending.setdefault(
                            fragment.index,
                            {"id": "", "name": "", "arguments": ""},
                        )
                        if fragment.id:
                            slot["id"] = fragment.id
                        if fragment.function is not None:
                            if fragment.function.name:
                                slot["name"] = fragment.function.name
                            if fragment.function.arguments:
                                slot["arguments"] += fragment.function.arguments

                    if choice.finish_reason:
                        finish_reason = choice.finish_reason
        except openai.APIError as exc:
            raise self._translate_error(exc) from exc

        tool_calls: list[LLMToolCall] = []
        for index in sorted(pending):
            slot = pending[index]

            if not slot["id"] or not slot["name"]:
                raise LLMInvalidResponseError(
                    "The language model returned an incomplete tool call."
                )

            try:
                arguments = json.loads(slot["arguments"] or "{}")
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
                    id=slot["id"],
                    name=slot["name"],
                    arguments=arguments,
                )
            )

        content = "".join(parts).strip()

        yield LLMStreamEvent(
            type=LLMStreamEventType.COMPLETED,
            response=LLMResponse(
                content=content or None,
                tool_calls=tuple(tool_calls),
                finish_reason=_FINISH_REASONS.get(
                    finish_reason,
                    LLMFinishReason.OTHER,
                ),
                usage=LLMUsage(
                    prompt_tokens=usage.prompt_tokens if usage else 0,
                    completion_tokens=usage.completion_tokens if usage else 0,
                    total_tokens=usage.total_tokens if usage else 0,
                ),
                provider=self._provider_name,
                model=model_name,
            ),
        )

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
