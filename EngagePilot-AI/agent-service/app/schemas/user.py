from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr


class UserRead(BaseModel):
    """Public user data returned by the API."""

    id: UUID
    email: EmailStr
    full_name: str

    is_active: bool
    is_verified: bool
    is_platform_admin: bool

    last_login_at: datetime | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(
        from_attributes=True,
    )
