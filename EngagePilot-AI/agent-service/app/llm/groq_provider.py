from functools import cached_property
from typing import Any

from langchain_core.language_models.chat_models import (
    BaseChatModel,
)
from langchain_groq import ChatGroq

from app.core.config import settings
from app.llm.base import BaseLLMProvider
from app.llm.exceptions import LLMConfigurationError


class GroqLLMProvider(BaseLLMProvider):
    """Provide Groq-hosted language models to EngagePilot."""

    def _get_api_key(self) -> str:
        """Return the configured Groq API key."""

        if settings.groq_api_key is None:
            raise LLMConfigurationError(
                "GROQ_API_KEY is not configured."
            )

        api_key = (
            settings.groq_api_key
            .get_secret_value()
            .strip()
        )

        if not api_key:
            raise LLMConfigurationError(
                "GROQ_API_KEY is empty."
            )

        return api_key

    def _uses_qwen_reasoning_model(self) -> bool:
        """Return whether the configured model supports Qwen reasoning."""

        return (
            settings.groq_chat_model
            .strip()
            .lower()
            .startswith("qwen/")
        )

    @cached_property
    def chat_model(self) -> ChatGroq:
        """Create and cache the shared Groq chat model."""

        model_options: dict[str, Any] = {}

        # EngagePilot returns customer-facing text and deterministic
        # routing JSON. Qwen reasoning text must never be included in
        # those responses, so use the model's supported non-thinking mode.
        if self._uses_qwen_reasoning_model():
            model_options["reasoning_effort"] = "none"

        return ChatGroq(
            model=settings.groq_chat_model,
            api_key=self._get_api_key(),
            temperature=settings.groq_temperature,
            max_tokens=settings.groq_max_tokens,
            timeout=settings.groq_timeout_seconds,
            max_retries=settings.groq_max_retries,
            **model_options,
        )

    def get_chat_model(self) -> BaseChatModel:
        """Return the normal Groq chat model."""

        return self.chat_model

    def get_json_model(self) -> Any:
        """Return Groq configured to produce one JSON object."""

        return self.chat_model.bind(
            response_format={
                "type": "json_object",
            }
        )
