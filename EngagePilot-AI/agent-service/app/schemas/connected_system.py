from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import (
    AnyHttpUrl,
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)


ConnectionStatus = Literal[
    "pending",
    "connected",
    "error",
    "disabled",
]


class ConnectedSystemCreate(BaseModel):
    """Payload used to connect an external system."""

    connector_definition_id: UUID

    name: str = Field(
        min_length=2,
        max_length=160,
    )

    external_identifier: str | None = Field(
        default=None,
        max_length=255,
    )

    base_url: AnyHttpUrl | None = None

    settings: dict[str, Any] = Field(
        default_factory=dict,
    )

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        """Normalize the connected-system name."""

        cleaned_value = " ".join(value.split())

        if not cleaned_value:
            raise ValueError(
                "Connected system name is required."
            )

        return cleaned_value

    @field_validator("external_identifier")
    @classmethod
    def normalize_external_identifier(
        cls,
        value: str | None,
    ) -> str | None:
        """Normalize an optional external identifier."""

        if value is None:
            return None

        cleaned_value = value.strip()

        return cleaned_value or None


class ConnectedSystemUpdate(BaseModel):
    """Payload used to update a connected system."""

    name: str | None = Field(
        default=None,
        min_length=2,
        max_length=160,
    )

    external_identifier: str | None = Field(
        default=None,
        max_length=255,
    )

    base_url: AnyHttpUrl | None = None

    settings: dict[str, Any] | None = None

    is_active: bool | None = None

    @field_validator("name")
    @classmethod
    def normalize_name(
        cls,
        value: str | None,
    ) -> str | None:
        """Normalize an optional name."""

        if value is None:
            return None

        cleaned_value = " ".join(value.split())

        if not cleaned_value:
            raise ValueError(
                "Connected system name cannot be empty."
            )

        return cleaned_value


class ConnectedSystemRead(BaseModel):
    """Connected-system data returned by the API."""

    id: UUID
    organization_id: UUID
    connector_definition_id: UUID

    name: str
    external_identifier: str | None
    base_url: str | None

    status: ConnectionStatus
    settings: dict[str, Any]

    last_synced_at: datetime | None
    is_active: bool

    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(
        from_attributes=True,
    )


class ConnectedSystemListResponse(BaseModel):
    """Paginated collection of connected systems."""

    items: list[ConnectedSystemRead]
    total: int
    limit: int
    offset: int