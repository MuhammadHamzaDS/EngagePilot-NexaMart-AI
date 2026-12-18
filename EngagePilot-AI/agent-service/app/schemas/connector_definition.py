from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


ConnectorType = Literal[
    "oauth",
    "api",
    "native",
    "plugin",
]


class ConnectorDefinitionCreate(BaseModel):
    """Payload used to create a connector definition."""

    key: str = Field(
        min_length=2,
        max_length=100,
        pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$",
    )
    name: str = Field(
        min_length=2,
        max_length=160,
    )
    description: str | None = Field(
        default=None,
        max_length=2000,
    )
    connector_type: ConnectorType
    version: str = Field(
        default="1.0.0",
        min_length=1,
        max_length=30,
    )

    @field_validator("key")
    @classmethod
    def normalize_key(cls, value: str) -> str:
        """Normalize the connector key."""

        return value.strip().lower()

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        """Normalize the connector display name."""

        return " ".join(value.split())


class ConnectorDefinitionUpdate(BaseModel):
    """Payload used to update a connector definition."""

    name: str | None = Field(
        default=None,
        min_length=2,
        max_length=160,
    )
    description: str | None = Field(
        default=None,
        max_length=2000,
    )
    connector_type: ConnectorType | None = None
    version: str | None = Field(
        default=None,
        min_length=1,
        max_length=30,
    )
    is_active: bool | None = None


class ConnectorDefinitionRead(BaseModel):
    """Connector definition returned by the API."""

    id: UUID
    key: str
    name: str
    description: str | None
    connector_type: ConnectorType
    version: str
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(
        from_attributes=True,
    )


class ConnectorDefinitionListResponse(BaseModel):
    """Paginated collection of connector definitions."""

    items: list[ConnectorDefinitionRead]
    total: int
    limit: int
    offset: int