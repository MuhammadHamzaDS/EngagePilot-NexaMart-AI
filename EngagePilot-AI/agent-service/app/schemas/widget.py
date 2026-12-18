from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class WidgetPageContext(BaseModel):
    """Safe browser page metadata supplied by the public widget."""

    url: str | None = Field(default=None, max_length=2000)
    title: str | None = Field(default=None, max_length=300)

    @field_validator("url", "title", mode="before")
    @classmethod
    def normalize_optional_text(cls, value: Any) -> Any:
        if not isinstance(value, str):
            return value

        normalized = " ".join(value.split()).strip()
        return normalized or None


class WidgetSessionRequest(BaseModel):
    """Start a public guest widget session for one connected store."""

    connection_id: UUID
    page: WidgetPageContext | None = None
    preferred_language: str = Field(
        default="auto",
        min_length=2,
        max_length=30,
    )

    @field_validator("preferred_language", mode="before")
    @classmethod
    def normalize_language(cls, value: Any) -> Any:
        if not isinstance(value, str):
            return value

        return value.strip() or "auto"


class WidgetSessionResponse(BaseModel):
    """Short-lived browser session returned to the standalone widget."""

    connection_id: UUID
    conversation_id: UUID
    session_id: UUID
    customer_session_token: str
    session_token: str
    token_type: str = "customer_session"
    expires_at: datetime
    identity_mode: Literal["guest", "verified"] = "guest"


class WidgetChatRequest(BaseModel):
    """One public widget message bound to an existing widget session."""

    connection_id: UUID
    session_id: UUID
    message: str = Field(min_length=1, max_length=20000)
    page: WidgetPageContext | None = None

    @field_validator("message", mode="before")
    @classmethod
    def normalize_message(cls, value: Any) -> Any:
        if not isinstance(value, str):
            return value

        return value.strip()


class WidgetActionRequest(BaseModel):
    """Confirm or cancel the currently pending customer action."""

    session_id: UUID
    execution_id: UUID | None = None


class WidgetQuickAction(BaseModel):
    """One safe quick action exposed by public widget configuration."""

    label: str
    prompt: str


class WidgetPublicConfigResponse(BaseModel):
    """Public, non-secret configuration for one widget installation."""

    connection_id: UUID
    enabled: bool
    connection_name: str
    brand_name: str
    welcome_message: str
    accent: str
    position: Literal["bottom-right", "bottom-left"]
    quick_actions: list[WidgetQuickAction]
    guest_capabilities: list[str]
    authenticated_customer_capabilities: bool


class WidgetChatResponse(BaseModel):
    """Compact response contract consumed by the standalone widget SDK."""

    type: Literal["text", "confirmation", "error"] = "text"
    message_type: str = "text"
    text: str
    message: str
    route: str | None = None
    capability_key: str | None = None
    processing_status: str
    confirmation_required: bool = False
    execution_id: UUID | None = None
    conversation_id: UUID
    agent_run_id: UUID | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
