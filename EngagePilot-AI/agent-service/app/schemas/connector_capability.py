from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)


IMPLEMENTATION_KEY_PATTERN = (
    r"^[a-z][a-z0-9_-]*(?:\.[a-z][a-z0-9_-]*)*$"
)


class CapabilitySummary(BaseModel):
    """Summary of a general capability."""

    id: UUID
    key: str
    name: str
    module_key: str
    action_type: str
    risk_level: str
    default_execution_mode: str
    is_active: bool

    model_config = ConfigDict(
        from_attributes=True,
    )


class ConnectorCapabilityCreate(BaseModel):
    """Payload used to map a capability to a connector."""

    capability_definition_id: UUID

    implementation_key: str = Field(
        min_length=3,
        max_length=180,
        pattern=IMPLEMENTATION_KEY_PATTERN,
    )

    configuration_schema: dict[str, Any] = Field(
        default_factory=dict,
    )

    @field_validator(
        "implementation_key",
        mode="before",
    )
    @classmethod
    def normalize_implementation_key(
        cls,
        value: Any,
    ) -> Any:
        """Normalize the implementation key before validation."""

        if isinstance(value, str):
            return value.strip().lower()

        return value


class ConnectorCapabilityUpdate(BaseModel):
    """Payload used to update a connector capability."""

    implementation_key: str | None = Field(
        default=None,
        min_length=3,
        max_length=180,
        pattern=IMPLEMENTATION_KEY_PATTERN,
    )

    configuration_schema: dict[str, Any] | None = None

    is_active: bool | None = None

    @field_validator(
        "implementation_key",
        mode="before",
    )
    @classmethod
    def normalize_implementation_key(
        cls,
        value: Any,
    ) -> Any:
        """Normalize an optional implementation key."""

        if isinstance(value, str):
            return value.strip().lower()

        return value


class ConnectorCapabilityRead(BaseModel):
    """Connector capability returned by the API."""

    id: UUID
    connector_definition_id: UUID
    capability_definition_id: UUID

    implementation_key: str
    configuration_schema: dict[str, Any]
    is_active: bool

    capability_definition: CapabilitySummary

    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(
        from_attributes=True,
    )


class ConnectorCapabilityListResponse(BaseModel):
    """Paginated connector capability collection."""

    items: list[ConnectorCapabilityRead]
    total: int
    limit: int
    offset: int