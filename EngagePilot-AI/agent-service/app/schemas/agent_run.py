from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.agent_core.router_schema import (
    AgentLanguage,
    AgentRoute,
)
from app.schemas.agent_router import WorkflowStatus


AgentRunStatus = Literal[
    "routing",
    "routed",
    "failed",
]

AgentRunProcessingStatus = Literal[
    "not_started",
    "processing",
    "awaiting_tool",
    "awaiting_customer_confirmation",
    "awaiting_owner_approval",
    "awaiting_rag",
    "awaiting_rag_and_tool",
    "blocked",
    "completed",
    "failed",
]


class AgentRunCreate(BaseModel):
    """Payload used to route one saved conversation message."""

    message_id: UUID


class AgentRunRead(BaseModel):
    """Agent run returned by the API."""

    id: UUID

    organization_id: UUID
    connected_system_id: UUID
    conversation_id: UUID

    source_message_id: UUID
    response_message_id: UUID | None
    capability_execution_id: UUID | None

    status: AgentRunStatus
    processing_status: AgentRunProcessingStatus

    route: AgentRoute | None
    workflow_status: WorkflowStatus | None

    capability_key: str | None
    arguments: dict[str, Any]

    normalized_user_request: str | None

    detected_language: AgentLanguage | None
    response_language: AgentLanguage | None

    clarification_question: str | None

    confidence: float | None
    decision_note: str | None

    error_message: str | None
    processing_error_message: str | None

    run_metadata: dict[str, Any]

    started_at: datetime
    completed_at: datetime | None

    processing_started_at: datetime | None
    processed_at: datetime | None

    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(
        from_attributes=True,
    )