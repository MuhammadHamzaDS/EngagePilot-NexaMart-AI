import re
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)


CredentialType = Literal[
    "api_token",
    "oauth2",
    "basic_auth",
    "custom",
]


class ConnectionCredentialUpsert(BaseModel):
    """Payload used to securely save connection credentials."""

    credential_type: CredentialType

    credentials: dict[str, str] = Field(
        min_length=1,
        max_length=25,
    )

    expires_at: datetime | None = None

    @field_validator("credentials")
    @classmethod
    def validate_credentials(
        cls,
        value: dict[str, str],
    ) -> dict[str, str]:
        """Validate credential keys and values."""

        validated_credentials: dict[str, str] = {}

        for key, secret_value in value.items():
            normalized_key = key.strip().lower()

            if not re.fullmatch(
                r"[a-z][a-z0-9_]{1,99}",
                normalized_key,
            ):
                raise ValueError(
                    "Credential keys must use lowercase "
                    "letters, numbers and underscores."
                )

            normalized_value = secret_value.strip()

            if not normalized_value:
                raise ValueError(
                    f"Credential value for '{normalized_key}' "
                    "cannot be empty."
                )

            if len(normalized_value) > 10000:
                raise ValueError(
                    f"Credential value for '{normalized_key}' "
                    "is too long."
                )

            validated_credentials[
                normalized_key
            ] = normalized_value

        return validated_credentials


class ConnectionCredentialRead(BaseModel):
    """Non-sensitive credential metadata returned by the API."""

    id: UUID
    connected_system_id: UUID
    credential_type: CredentialType
    credential_keys: list[str]
    expires_at: datetime | None
    last_rotated_at: datetime
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(
        from_attributes=True,
    )