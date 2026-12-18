from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr

from app.schemas.user import UserRead


OrganizationRole = Literal[
    "owner",
    "admin",
    "support_agent",
    "marketing_manager",
    "viewer",
]


class OrganizationMembershipCreate(BaseModel):
    """Add an existing user to an organization."""

    email: EmailStr
    role: OrganizationRole = "viewer"


class OrganizationMembershipUpdate(BaseModel):
    """Update a member role or active state."""

    role: OrganizationRole | None = None
    is_active: bool | None = None


class OrganizationMembershipSummary(BaseModel):
    """Compact membership data included in auth responses."""

    id: UUID
    organization_id: UUID
    role: OrganizationRole
    is_active: bool

    model_config = ConfigDict(
        from_attributes=True,
    )


class OrganizationMembershipRead(BaseModel):
    """Organization membership returned by team APIs."""

    id: UUID
    organization_id: UUID
    user_id: UUID

    role: OrganizationRole
    is_active: bool

    user: UserRead

    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(
        from_attributes=True,
    )
