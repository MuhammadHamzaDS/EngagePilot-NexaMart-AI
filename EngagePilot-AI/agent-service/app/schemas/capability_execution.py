from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)

from app.schemas.capability_definition import (
    CAPABILITY_KEY_PATTERN,
)


RequestedByType = Literal[
    "customer",
    "owner",
    "agent",
    "system",
]

ExecutionStatus = Literal[
    "blocked",
    "ready",
    "awaiting_customer_confirmation",
    "awaiting_owner_approval",
    "executing",
    "succeeded",
    "failed",
    "cancelled",
]

AccessDecision = Literal[
    "execute_directly",
    "customer_confirmation_required",
    "owner_approval_required",
    "blocked",
]

ExecutionMode = Literal[
    "disabled",
    "direct",
    "customer_confirmation",
    "owner_approval",
]


class CapabilityExecutionPrepare(BaseModel):
    """Payload used to prepare a capability execution."""

    connection_id: UUID

    capability_key: str = Field(
        min_length=3,
        max_length=150,
        pattern=CAPABILITY_KEY_PATTERN,
    )

    requested_by_type: RequestedByType

    requested_by_id: str | None = Field(
        default=None,
        max_length=255,
    )

    input_payload: dict[str, Any] = Field(
        default_factory=dict,
    )

    idempotency_key: str | None = Field(
        default=None,
        min_length=3,
        max_length=160,
        pattern=r"^[A-Za-z0-9][A-Za-z0-9._:-]*$",
    )

    @field_validator(
        "capability_key",
        mode="before",
    )
    @classmethod
    def normalize_capability_key(
        cls,
        value: Any,
    ) -> Any:
        """Normalize the capability key before validation."""

        if isinstance(value, str):
            return value.strip().lower()

        return value

    @field_validator(
        "requested_by_id",
        "idempotency_key",
        mode="before",
    )
    @classmethod
    def normalize_optional_string(
        cls,
        value: Any,
    ) -> Any:
        """Normalize optional string fields."""

        if not isinstance(value, str):
            return value

        cleaned_value = value.strip()

        return cleaned_value or None


class CapabilityExecutionCancel(BaseModel):
    """Payload used to cancel a capability execution."""

    reason: str = Field(
        min_length=3,
        max_length=1000,
    )

    @field_validator("reason")
    @classmethod
    def normalize_reason(
        cls,
        value: str,
    ) -> str:
        """Normalize the cancellation reason."""

        return " ".join(value.split())


class CapabilityExecutionRead(BaseModel):
    """Capability execution returned by the API."""

    id: UUID

    organization_id: UUID
    connected_system_id: UUID
    capability_definition_id: UUID

    requested_by_type: RequestedByType
    requested_by_id: str | None

    status: ExecutionStatus
    access_decision: AccessDecision
    execution_mode: ExecutionMode
    access_reason: str

    input_payload: dict[str, Any]
    output_payload: dict[str, Any] | None
    error_message: str | None

    idempotency_key: str | None

    confirmed_at: datetime | None
    approved_at: datetime | None
    started_at: datetime | None
    completed_at: datetime | None

    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(
        from_attributes=True,
    )

class PendingCapabilityExecutionRead(CapabilityExecutionRead):
    """Owner approval queue item enriched for dashboard display."""

    connection_name: str
    capability_key: str
    capability_name: str
