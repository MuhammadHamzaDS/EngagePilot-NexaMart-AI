from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


ExecutionMode = Literal[
    "disabled",
    "direct",
    "customer_confirmation",
    "owner_approval",
]


class CapabilityPolicySummary(BaseModel):
    """Summary of a capability assigned to a connection."""

    id: UUID
    key: str
    name: str
    description: str | None
    module_key: str
    action_type: str
    risk_level: str
    default_execution_mode: str
    is_active: bool

    model_config = ConfigDict(
        from_attributes=True,
    )


class ConnectionCapabilityPolicyUpdate(BaseModel):
    """Payload used to update a connection capability policy."""

    is_enabled: bool | None = None

    execution_mode: ExecutionMode | None = None

    settings: dict[str, Any] | None = Field(
        default=None,
    )


class ConnectionCapabilityPolicyRead(BaseModel):
    """Capability policy returned by the API."""

    id: UUID
    connected_system_id: UUID
    capability_definition_id: UUID

    is_enabled: bool
    execution_mode: ExecutionMode
    settings: dict[str, Any]

    capability_definition: CapabilityPolicySummary

    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(
        from_attributes=True,
    )


class ConnectionCapabilityPolicyListResponse(BaseModel):
    """Paginated capability policies for a connection."""

    items: list[ConnectionCapabilityPolicyRead]
    total: int
    limit: int
    offset: int


class ConnectionCapabilitySyncResponse(BaseModel):
    """Result returned after synchronizing connection policies."""

    connection_id: UUID
    total_supported_capabilities: int
    created_policies: int