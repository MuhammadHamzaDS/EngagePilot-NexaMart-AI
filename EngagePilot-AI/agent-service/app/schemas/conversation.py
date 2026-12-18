from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)


ConversationChannel = Literal[
    "widget",
    "dashboard",
    "api",
]

ConversationStatus = Literal[
    "active",
    "closed",
    "archived",
]

MessageSenderType = Literal[
    "customer",
    "assistant",
    "owner",
    "system",
    "tool",
]

MessageType = Literal[
    "text",
    "action_request",
    "action_result",
    "confirmation_request",
    "approval_request",
    "error",
]


class ConversationCreate(BaseModel):
    """Payload used to create a conversation."""

    organization_id: UUID
    connected_system_id: UUID

    external_customer_id: str | None = Field(
        default=None,
        max_length=255,
    )

    title: str | None = Field(
        default=None,
        max_length=255,
    )

    channel: ConversationChannel = "widget"

    preferred_language: str = Field(
        default="auto",
        min_length=2,
        max_length=30,
    )

    conversation_metadata: dict[str, Any] = Field(
        default_factory=dict,
    )

    @field_validator(
        "external_customer_id",
        "title",
        mode="before",
    )
    @classmethod
    def normalize_optional_text(
        cls,
        value: Any,
    ) -> Any:
        """Normalize optional text fields."""

        if not isinstance(value, str):
            return value

        normalized_value = " ".join(value.split())

        return normalized_value or None

    @field_validator(
        "preferred_language",
        mode="before",
    )
    @classmethod
    def normalize_language(
        cls,
        value: Any,
    ) -> Any:
        """Normalize preferred language code."""

        if not isinstance(value, str):
            return value

        return value.strip() or "auto"


class ConversationUpdate(BaseModel):
    """Payload used to update a conversation."""

    title: str | None = Field(
        default=None,
        max_length=255,
    )

    status: ConversationStatus | None = None

    preferred_language: str | None = Field(
        default=None,
        min_length=2,
        max_length=30,
    )

    conversation_metadata: dict[str, Any] | None = None

    @field_validator(
        "title",
        "preferred_language",
        mode="before",
    )
    @classmethod
    def normalize_optional_text(
        cls,
        value: Any,
    ) -> Any:
        """Normalize optional update fields."""

        if not isinstance(value, str):
            return value

        normalized_value = " ".join(value.split())

        return normalized_value or None


class ConversationRead(BaseModel):
    """Conversation returned by the API."""

    id: UUID

    organization_id: UUID
    connected_system_id: UUID

    external_customer_id: str | None
    title: str | None

    channel: ConversationChannel
    status: ConversationStatus
    preferred_language: str

    conversation_metadata: dict[str, Any]

    last_message_at: datetime
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(
        from_attributes=True,
    )


class ConversationMessageCreate(BaseModel):
    """Payload used to create a conversation message."""

    sender_type: MessageSenderType

    message_type: MessageType = "text"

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


class ConversationMessageRead(BaseModel):
    """Conversation message returned by the API."""

    id: UUID
    conversation_id: UUID

    sender_type: MessageSenderType
    message_type: MessageType

    content: str
    language_code: str | None
    normalized_text: str | None

    message_metadata: dict[str, Any]

    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(
        from_attributes=True,
    )
