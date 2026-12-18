from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field


VerificationStatus = Literal[
    "verified",
    "failed",
]

ConnectionStatus = Literal[
    "connected",
    "error",
]


class ConnectionVerificationResponse(BaseModel):
    """Result of a connected-system verification attempt."""

    connection_id: UUID
    connector_definition_id: UUID
    connector_key: str

    verification_status: VerificationStatus
    connection_status: ConnectionStatus

    external_identifier: str | None
    display_name: str | None

    message: str

    metadata: dict[str, Any] = Field(
        default_factory=dict,
    )

    verified_at: datetime