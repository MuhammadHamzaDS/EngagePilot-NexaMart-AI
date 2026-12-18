from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from anyio import to_thread
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.security import (
    create_access_token,
    create_refresh_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)
from app.core.slug import create_slug
from app.models.organization_membership import (
    OrganizationMembership,
)
from app.models.user import User
from app.repositories.organization import (
    organization_repository,
)
from app.repositories.organization_membership import (
    organization_membership_repository,
)
from app.repositories.refresh_token import (
    refresh_token_repository,
)
from app.repositories.user import user_repository
from app.schemas.auth import (
    LoginRequest,
    RegisterRequest,
    TokenPair,
)


class EmailAlreadyRegisteredError(Exception):
    """Raised when a user email is already registered."""


class RegistrationOrganizationConflictError(Exception):
    """Raised when a registration organization slug already exists."""


class InvalidCredentialsError(Exception):
    """Raised when email or password credentials are invalid."""


class InactiveUserError(Exception):
    """Raised when a disabled user attempts authentication."""


class InvalidRefreshTokenError(Exception):
    """Raised when a refresh token is invalid, revoked or expired."""


@dataclass(frozen=True)
class AuthServiceResult:
    """Internal authenticated session result."""

    user: User
    memberships: list[OrganizationMembership]
    tokens: TokenPair


class AuthService:
    """Register users and manage access/refresh token sessions."""

    async def register(
        self,
        session: AsyncSession,
        *,
        payload: RegisterRequest,
        user_agent: str | None,
        ip_address: str | None,
    ) -> AuthServiceResult:
        """Register an owner and create their organization."""

        email = str(payload.email).strip().lower()

        existing_user = await user_repository.get_by_email(
            session,
            email,
        )

        if existing_user is not None:
            raise EmailAlreadyRegisteredError(
                "A user with this email already exists."
            )

        organization_slug = create_slug(
            payload.organization_slug
            or payload.organization_name
        )

        existing_organization = (
            await organization_repository.get_by_slug(
                session,
                organization_slug,
            )
        )

        if existing_organization is not None:
            raise RegistrationOrganizationConflictError(
                "An organization with this slug already exists."
            )

        password_hash = await to_thread.run_sync(
            hash_password,
            payload.password,
        )

        try:
            user = await user_repository.create(
                session,
                email=email,
                full_name=payload.full_name,
                password_hash=password_hash,
            )

            organization = await organization_repository.create(
                session,
                name=payload.organization_name,
                slug=organization_slug,
            )

            membership = (
                await organization_membership_repository.create(
                    session,
                    organization_id=organization.id,
                    user_id=user.id,
                    role="owner",
                )
            )

            tokens = await self._issue_tokens(
                session,
                user_id=user.id,
                user_agent=user_agent,
                ip_address=ip_address,
            )

            await session.commit()
            await session.refresh(user)

        except IntegrityError as exc:
            await session.rollback()

            raise EmailAlreadyRegisteredError(
                "The email or organization slug already exists."
            ) from exc

        return AuthServiceResult(
            user=user,
            memberships=[membership],
            tokens=tokens,
        )

    async def login(
        self,
        session: AsyncSession,
        *,
        payload: LoginRequest,
        user_agent: str | None,
        ip_address: str | None,
    ) -> AuthServiceResult:
        """Authenticate a user and issue a token pair."""

        email = str(payload.email).strip().lower()

        user = await user_repository.get_by_email(
            session,
            email,
        )

        if user is None:
            raise InvalidCredentialsError(
                "The email or password is incorrect."
            )

        password_is_valid = await to_thread.run_sync(
            verify_password,
            payload.password,
            user.password_hash,
        )

        if not password_is_valid:
            raise InvalidCredentialsError(
                "The email or password is incorrect."
            )

        if not user.is_active:
            raise InactiveUserError(
                "This user account is disabled."
            )

        user.last_login_at = datetime.now(UTC)

        tokens = await self._issue_tokens(
            session,
            user_id=user.id,
            user_agent=user_agent,
            ip_address=ip_address,
        )

        await session.commit()
        await session.refresh(user)

        memberships = (
            await organization_membership_repository
            .list_active_by_user(
                session,
                user_id=user.id,
            )
        )

        return AuthServiceResult(
            user=user,
            memberships=memberships,
            tokens=tokens,
        )

    async def refresh(
        self,
        session: AsyncSession,
        *,
        raw_refresh_token: str,
        user_agent: str | None,
        ip_address: str | None,
    ) -> AuthServiceResult:
        """Rotate a valid refresh token."""

        token_hash = hash_refresh_token(
            raw_refresh_token
        )

        stored_token = (
            await refresh_token_repository
            .get_by_hash_for_update(
                session,
                token_hash=token_hash,
            )
        )

        now = datetime.now(UTC)

        if (
            stored_token is None
            or stored_token.revoked_at is not None
            or stored_token.expires_at <= now
        ):
            raise InvalidRefreshTokenError(
                "The refresh token is invalid or has expired."
            )

        user = await user_repository.get_by_id(
            session,
            stored_token.user_id,
        )

        if user is None or not user.is_active:
            raise InvalidRefreshTokenError(
                "The refresh token user is unavailable."
            )

        stored_token.revoked_at = now

        tokens, replacement_token_id = (
            await self._issue_tokens_with_record_id(
                session,
                user_id=user.id,
                user_agent=user_agent,
                ip_address=ip_address,
            )
        )

        stored_token.replaced_by_token_id = (
            replacement_token_id
        )

        await session.commit()
        await session.refresh(user)

        memberships = (
            await organization_membership_repository
            .list_active_by_user(
                session,
                user_id=user.id,
            )
        )

        return AuthServiceResult(
            user=user,
            memberships=memberships,
            tokens=tokens,
        )

    async def logout(
        self,
        session: AsyncSession,
        *,
        raw_refresh_token: str,
    ) -> None:
        """Revoke a refresh token without revealing whether it existed."""

        token_hash = hash_refresh_token(
            raw_refresh_token
        )

        stored_token = (
            await refresh_token_repository
            .get_by_hash_for_update(
                session,
                token_hash=token_hash,
            )
        )

        if (
            stored_token is not None
            and stored_token.revoked_at is None
        ):
            stored_token.revoked_at = datetime.now(UTC)

        await session.commit()

    async def _issue_tokens(
        self,
        session: AsyncSession,
        *,
        user_id: UUID,
        user_agent: str | None,
        ip_address: str | None,
    ) -> TokenPair:
        """Issue tokens and persist the refresh-token hash."""

        tokens, _ = await self._issue_tokens_with_record_id(
            session,
            user_id=user_id,
            user_agent=user_agent,
            ip_address=ip_address,
        )

        return tokens

    async def _issue_tokens_with_record_id(
        self,
        session: AsyncSession,
        *,
        user_id: UUID,
        user_agent: str | None,
        ip_address: str | None,
    ) -> tuple[TokenPair, UUID]:
        """Issue tokens and return the refresh-token row ID."""

        access_token, access_expires_at = (
            create_access_token(
                user_id=user_id,
            )
        )

        (
            raw_refresh_token,
            refresh_token_hash,
            refresh_expires_at,
        ) = create_refresh_token()

        stored_refresh_token = (
            await refresh_token_repository.create(
                session,
                user_id=user_id,
                token_hash=refresh_token_hash,
                expires_at=refresh_expires_at,
                user_agent=user_agent,
                ip_address=ip_address,
            )
        )

        token_pair = TokenPair(
            access_token=access_token,
            refresh_token=raw_refresh_token,
            access_token_expires_at=(
                access_expires_at
            ),
            refresh_token_expires_at=(
                refresh_expires_at
            ),
        )

        return token_pair, stored_refresh_token.id


auth_service = AuthService()
