from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.schemas.capability_definition import (
    CAPABILITY_KEY_PATTERN,
)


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

ActionType = Literal[
    "read",
    "write",
]

RiskLevel = Literal[
    "low",
    "medium",
    "high",
    "critical",
]


class CapabilityAccessRequest(BaseModel):
    """Payload used to evaluate access to a capability."""

    connection_id: UUID

    capability_key: str = Field(
        min_length=3,
        max_length=150,
        pattern=CAPABILITY_KEY_PATTERN,
    )

    context: dict[str, Any] = Field(
        default_factory=dict,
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


class CapabilityAccessResponse(BaseModel):
    """Capability authorization decision."""

    connection_id: UUID
    connector_definition_id: UUID
    capability_definition_id: UUID

    capability_key: str
    action_type: ActionType
    risk_level: RiskLevel

    supported_by_connector: bool
    policy_configured: bool
    is_enabled: bool

    execution_mode: ExecutionMode
    decision: AccessDecision

    allowed_now: bool
    reason: str