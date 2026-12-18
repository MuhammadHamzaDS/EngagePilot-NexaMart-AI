from abc import ABC, abstractmethod
from typing import Any

from langchain_core.language_models.chat_models import (
    BaseChatModel,
)


class BaseLLMProvider(ABC):
    """Define the interface implemented by LLM providers."""

    @abstractmethod
    def get_chat_model(self) -> BaseChatModel:
        """Return the standard conversational chat model."""

    @abstractmethod
    def get_json_model(self) -> Any:
        """Return a chat model configured for JSON output."""