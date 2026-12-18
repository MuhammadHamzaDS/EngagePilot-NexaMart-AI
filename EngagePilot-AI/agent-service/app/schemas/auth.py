from datetime import datetime
from uuid import UUID

from pydantic import (
    BaseModel,
    EmailStr,
    Field,
    field_validator,
)

from app.schemas.organization_membership import (
    OrganizationMembershipSummary,
)
from app.schemas.user import UserRead


class RegisterRequest(BaseModel):
    """Register an owner and create a new organization."""

    email: EmailStr

    full_name: str = Field(
        min_length=2,
        max_length=160,
    )

    password: str = Field(
        min_length=10,
        max_length=128,
    )

    organization_name: str = Field(
        min_length=2,
        max_length=160,
    )

    organization_slug: str | None = Field(
        default=None,
        min_length=2,
        max_length=160,
    )

    @field_validator(
        "full_name",
        "organization_name",
        mode="before",
    )
    @classmethod
    def normalize_names(
        cls,
        value: object,
    ) -> object:
        """Normalize user and organization names."""

        if not isinstance(value, str):
            return value

        return " ".join(value.split())


class LoginRequest(BaseModel):
    """Authenticate a user with email and password."""

    email: EmailStr
    password: str = Field(
        min_length=1,
        max_length=128,
    )


class RefreshAccessTokenRequest(BaseModel):
    """Rotate a refresh token and issue a new session."""

    refresh_token: str = Field(
        min_length=32,
        max_length=500,
    )


class LogoutRequest(BaseModel):
    """Revoke one refresh token."""

    refresh_token: str = Field(
        min_length=32,
        max_length=500,
    )


class TokenPair(BaseModel):
    """Access and refresh tokens returned after authentication."""

    access_token: str
    refresh_token: str

    token_type: str = "bearer"

    access_token_expires_at: datetime
    refresh_token_expires_at: datetime


class AuthSessionResponse(BaseModel):
    """Authenticated session returned by register/login/refresh."""

    user: UserRead
    memberships: list[OrganizationMembershipSummary]
    tokens: TokenPair


class CurrentUserResponse(BaseModel):
    """Current user and active organization memberships."""

    user: UserRead
    memberships: list[OrganizationMembershipSummary]


class TokenSubject(BaseModel):
    """Resolved access-token subject."""

    user_id: UUID
