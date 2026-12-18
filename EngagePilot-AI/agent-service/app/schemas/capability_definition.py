from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)


CAPABILITY_KEY_PATTERN = (
    r"^[a-z][a-z0-9_-]*(?:\.[a-z][a-z0-9_-]*)*$"
)

MODULE_KEY_PATTERN = r"^[a-z][a-z0-9_-]*$"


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

ExecutionMode = Literal[
    "disabled",
    "direct",
    "customer_confirmation",
    "owner_approval",
]


class CapabilityDefinitionCreate(BaseModel):
    """Payload used to create a capability definition."""

    key: str = Field(
        min_length=3,
        max_length=150,
        pattern=CAPABILITY_KEY_PATTERN,
    )

    name: str = Field(
        min_length=2,
        max_length=160,
    )

    description: str | None = Field(
        default=None,
        max_length=2000,
    )

    module_key: str = Field(
        min_length=2,
        max_length=100,
        pattern=MODULE_KEY_PATTERN,
    )

    action_type: ActionType

    risk_level: RiskLevel

    default_execution_mode: ExecutionMode = "disabled"

    @field_validator(
        "key",
        mode="before",
    )
    @classmethod
    def normalize_key(cls, value: Any) -> Any:
        """Normalize the unique capability key before validation."""

        if isinstance(value, str):
            return value.strip().lower()

        return value

    @field_validator(
        "module_key",
        mode="before",
    )
    @classmethod
    def normalize_module_key(cls, value: Any) -> Any:
        """Normalize the module key before validation."""

        if isinstance(value, str):
            return value.strip().lower()

        return value

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        """Normalize the capability display name."""

        cleaned_value = " ".join(value.split())

        if not cleaned_value:
            raise ValueError(
                "Capability name is required."
            )

        return cleaned_value

    @field_validator("description")
    @classmethod
    def normalize_description(
        cls,
        value: str | None,
    ) -> str | None:
        """Normalize an optional description."""

        if value is None:
            return None

        cleaned_value = value.strip()

        return cleaned_value or None


class CapabilityDefinitionUpdate(BaseModel):
    """Payload used to update a capability definition."""

    name: str | None = Field(
        default=None,
        min_length=2,
        max_length=160,
    )

    description: str | None = Field(
        default=None,
        max_length=2000,
    )

    module_key: str | None = Field(
        default=None,
        min_length=2,
        max_length=100,
        pattern=MODULE_KEY_PATTERN,
    )

    action_type: ActionType | None = None

    risk_level: RiskLevel | None = None

    default_execution_mode: ExecutionMode | None = None

    is_active: bool | None = None

    @field_validator(
        "module_key",
        mode="before",
    )
    @classmethod
    def normalize_module_key(
        cls,
        value: Any,
    ) -> Any:
        """Normalize an optional module key before validation."""

        if isinstance(value, str):
            return value.strip().lower()

        return value

    @field_validator("name")
    @classmethod
    def normalize_name(
        cls,
        value: str | None,
    ) -> str | None:
        """Normalize an optional capability name."""

        if value is None:
            return None

        cleaned_value = " ".join(value.split())

        if not cleaned_value:
            raise ValueError(
                "Capability name cannot be empty."
            )

        return cleaned_value

    @field_validator("description")
    @classmethod
    def normalize_description(
        cls,
        value: str | None,
    ) -> str | None:
        """Normalize an optional description."""

        if value is None:
            return None

        cleaned_value = value.strip()

        return cleaned_value or None


class CapabilityDefinitionRead(BaseModel):
    """Capability definition returned by the API."""

    id: UUID
    key: str
    name: str
    description: str | None
    module_key: str
    action_type: ActionType
    risk_level: RiskLevel
    default_execution_mode: ExecutionMode
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(
        from_attributes=True,
    )


class CapabilityDefinitionListResponse(BaseModel):
    """Paginated collection of capability definitions."""

    items: list[CapabilityDefinitionRead]
    total: int
    limit: int
    offset: int