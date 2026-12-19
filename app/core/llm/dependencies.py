from functools import lru_cache
from typing import Annotated

from fastapi import Depends

from app.core.config import settings
from app.core.contracts.llm.client import AbstractLLMClient
from app.core.contracts.llm.errors import LLMConfigurationError
from app.integrations.llm.openai_compatible import OpenAICompatibleLLMClient


@lru_cache
def _build_llm_client() -> AbstractLLMClient:
    if settings.LLM_API_KEY is None:
        raise LLMConfigurationError("LLM_API_KEY is not configured.")

    return OpenAICompatibleLLMClient(
        provider_name=settings.LLM_PROVIDER_NAME,
        api_key=settings.LLM_API_KEY.get_secret_value(),
        base_url=settings.LLM_BASE_URL,
        model=settings.LLM_MODEL,
        timeout=settings.LLM_REQUEST_TIMEOUT,
        max_retries=settings.LLM_MAX_RETRIES,
        default_temperature=settings.LLM_TEMPERATURE,
        default_max_output_tokens=settings.LLM_MAX_OUTPUT_TOKENS,
    )


def get_llm_client() -> AbstractLLMClient:
    return _build_llm_client()


LLMClientDep = Annotated[AbstractLLMClient, Depends(get_llm_client)]