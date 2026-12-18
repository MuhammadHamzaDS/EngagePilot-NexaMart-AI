from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class OrganizationCreate(BaseModel):
    """Payload used to create an organization."""

    name: str = Field(
        min_length=2,
        max_length=160,
    )
    slug: str | None = Field(
        default=None,
        min_length=2,
        max_length=160,
    )

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        """Remove unnecessary whitespace from the name."""

        cleaned_value = " ".join(value.split())

        if not cleaned_value:
            raise ValueError(
                "Organization name is required."
            )

        return cleaned_value

    @field_validator("slug")
    @classmethod
    def validate_slug(
        cls,
        value: str | None,
    ) -> str | None:
        """Normalize an optional slug value."""

        if value is None:
            return None

        cleaned_value = value.strip()

        if not cleaned_value:
            return None

        return cleaned_value


class OrganizationUpdate(BaseModel):
    """Payload used to update an organization."""

    name: str | None = Field(
        default=None,
        min_length=2,
        max_length=160,
    )
    slug: str | None = Field(
        default=None,
        min_length=2,
        max_length=160,
    )
    is_active: bool | None = None

    @field_validator("name")
    @classmethod
    def validate_name(
        cls,
        value: str | None,
    ) -> str | None:
        """Normalize an optional organization name."""

        if value is None:
            return None

        cleaned_value = " ".join(value.split())

        if not cleaned_value:
            raise ValueError(
                "Organization name cannot be empty."
            )

        return cleaned_value


class OrganizationRead(BaseModel):
    """Organization data returned by the API."""

    id: UUID
    name: str
    slug: str
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(
        from_attributes=True,
    )


class OrganizationListResponse(BaseModel):
    """Paginated collection of organizations."""

    items: list[OrganizationRead]
    total: int
    limit: int
    offset: int