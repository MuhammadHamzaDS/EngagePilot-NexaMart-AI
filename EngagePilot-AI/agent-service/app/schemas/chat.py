from typing import Any, Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    Field,
    field_validator,
)

from app.schemas.agent_run import (
    AgentRunProcessingStatus,
    AgentRunRead,
)
from app.schemas.conversation import (
    ConversationMessageRead,
)


ChatSenderType = Literal[
    "customer",
    "owner",
]


class ConversationChatRequest(BaseModel):
    """Submit one customer or owner message to the agent."""

    sender_type: ChatSenderType = "customer"

    content: str = Field(
        min_length=1,
        max_length=20000,
    )

    language_code: str | None = Field(
        default=None,
        max_length=30,
    )

    message_metadata: dict[str, Any] = Field(
        default_factory=dict,
    )

    @field_validator(
        "content",
        mode="before",
    )
    @classmethod
    def normalize_content(
        cls,
        value: Any,
    ) -> Any:
        """Remove surrounding whitespace from message content."""

        if not isinstance(value, str):
            return value

        return value.strip()

    @field_validator(
        "language_code",
        mode="before",
    )
    @classmethod
    def normalize_language_code(
        cls,
        value: Any,
    ) -> Any:
        """Normalize an optional language code."""

        if not isinstance(value, str):
            return value

        normalized_value = value.strip()

        return normalized_value or None


class ConversationChatResponse(BaseModel):
    """Unified result returned by the conversation chat API."""

    conversation_id: UUID
    processing_status: AgentRunProcessingStatus

    is_terminal: bool
    requires_customer_confirmation: bool
    requires_owner_approval: bool

    user_message: ConversationMessageRead
    assistant_message: ConversationMessageRead | None
    agent_run: AgentRunRead
