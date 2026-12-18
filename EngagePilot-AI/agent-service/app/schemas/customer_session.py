from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, field_validator

from app.schemas.conversation import ConversationRead


class CustomerSessionBootstrapRequest(BaseModel):
    """Trusted store-backend request to bootstrap customer chat."""

    external_customer_id: str = Field(
        min_length=1,
        max_length=255,
    )
    title: str | None = Field(
        default=None,
        max_length=255,
    )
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
        """Normalize customer IDs and optional titles."""

        if not isinstance(value, str):
            return value

        normalized = " ".join(value.split())

        return normalized or None


class CustomerSessionBootstrapResponse(BaseModel):
    """Conversation and short-lived browser customer token."""

    conversation: ConversationRead
    customer_token: str
    token_type: str = "customer_session"
    expires_at: datetime
