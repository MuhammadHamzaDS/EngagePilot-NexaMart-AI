from functools import lru_cache
from typing import Any

from langchain_core.language_models.chat_models import (
    BaseChatModel,
)

from app.core.config import settings
from app.llm.base import BaseLLMProvider
from app.llm.exceptions import UnsupportedLLMProviderError
from app.llm.groq_provider import GroqLLMProvider


@lru_cache
def get_llm_provider() -> BaseLLMProvider:
    """Return the configured LLM provider."""

    provider_name = (
        settings.llm_provider
        .strip()
        .lower()
    )

    if provider_name == "groq":
        return GroqLLMProvider()

    raise UnsupportedLLMProviderError(
        f"Unsupported LLM provider: {provider_name}"
    )


def get_chat_model() -> BaseChatModel:
    """Return the configured standard chat model."""

    return get_llm_provider().get_chat_model()


def get_json_chat_model() -> Any:
    """Return the configured JSON-response chat model."""

    return get_llm_provider().get_json_model()