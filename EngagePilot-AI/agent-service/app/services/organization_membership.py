from collections.abc import Collection
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.organization_membership import (
    OrganizationMembership,
)
from app.repositories.organization import (
    organization_repository,
)
from app.repositories.organization_membership import (
    organization_membership_repository,
)
from app.repositories.user import user_repository
from app.schemas.organization_membership import (
    OrganizationMembershipCreate,
    OrganizationMembershipUpdate,
)


class MembershipOrganizationNotFoundError(Exception):
    """Raised when an organization does not exist."""


class MembershipNotFoundError(Exception):
    """Raised when an organization membership does not exist."""


class MembershipUserNotFoundError(Exception):
    """Raised when the selected user does not exist."""


class MembershipConflictError(Exception):
    """Raised when a membership already exists."""


class MembershipPermissionError(Exception):
    """Raised when an actor lacks organization permissions."""


class LastOwnerError(Exception):
    """Raised when an operation would remove the last active owner."""


class OrganizationMembershipService:
    """Manage organization users and enforce owner/admin rules."""

    async def require_roles(
        self,
        session: AsyncSession,
        *,
        organization_id: UUID,
        user_id: UUID,
        roles: Collection[str],
    ) -> OrganizationMembership:
        """Return an active membership or reject access."""

        membership = (
            await organization_membership_repository
            .get_by_organization_and_user(
                session,
                organization_id=organization_id,
                user_id=user_id,
            )
        )

        if (
            membership is None
            or not membership.is_active
            or membership.role not in roles
        ):
            raise MembershipPermissionError(
                "You do not have permission to manage this organization."
            )

        return membership

    async def list_members(
        self,
        session: AsyncSession,
        *,
        organization_id: UUID,
        actor_user_id: UUID,
        offset: int,
        limit: int,
    ) -> list[OrganizationMembership]:
        """List members for an organization."""

        await self._ensure_organization(
            session,
            organization_id,
        )

        await self.require_roles(
            session,
            organization_id=organization_id,
            user_id=actor_user_id,
            roles={
                "owner",
                "admin",
                "support_agent",
                "marketing_manager",
                "viewer",
            },
        )

        return (
            await organization_membership_repository
            .list_by_organization(
                session,
                organization_id=organization_id,
                offset=offset,
                limit=limit,
            )
        )

    async def add_member(
        self,
        session: AsyncSession,
        *,
        organization_id: UUID,
        actor_user_id: UUID,
        payload: OrganizationMembershipCreate,
    ) -> OrganizationMembership:
        """Add an existing user to an organization."""

        await self._ensure_organization(
            session,
            organization_id,
        )

        actor_membership = await self.require_roles(
            session,
            organization_id=organization_id,
            user_id=actor_user_id,
            roles={"owner", "admin"},
        )

        if (
            payload.role == "owner"
            and actor_membership.role != "owner"
        ):
            raise MembershipPermissionError(
                "Only an owner can assign the owner role."
            )

        user = await user_repository.get_by_email(
            session,
            str(payload.email).strip().lower(),
        )

        if user is None:
            raise MembershipUserNotFoundError(
                "No registered user was found with this email."
            )

        existing_membership = (
            await organization_membership_repository
            .get_by_organization_and_user(
                session,
                organization_id=organization_id,
                user_id=user.id,
            )
        )

        if existing_membership is not None:
            raise MembershipConflictError(
                "This user is already a member of the organization."
            )

        try:
            membership = (
                await organization_membership_repository.create(
                    session,
                    organization_id=organization_id,
                    user_id=user.id,
                    role=payload.role,
                )
            )

            await session.commit()

        except IntegrityError as exc:
            await session.rollback()

            raise MembershipConflictError(
                "This user is already a member of the organization."
            ) from exc

        refreshed_membership = (
            await organization_membership_repository.get_by_id(
                session,
                membership.id,
            )
        )

        if refreshed_membership is None:
            raise MembershipNotFoundError(
                "The created membership could not be loaded."
            )

        return refreshed_membership

    async def update_member(
        self,
        session: AsyncSession,
        *,
        organization_id: UUID,
        membership_id: UUID,
        actor_user_id: UUID,
        payload: OrganizationMembershipUpdate,
    ) -> OrganizationMembership:
        """Update a member role or active state."""

        actor_membership = await self.require_roles(
            session,
            organization_id=organization_id,
            user_id=actor_user_id,
            roles={"owner", "admin"},
        )

        membership = await self._get_membership(
            session,
            organization_id=organization_id,
            membership_id=membership_id,
        )

        if (
            payload.role == "owner"
            and actor_membership.role != "owner"
        ):
            raise MembershipPermissionError(
                "Only an owner can assign the owner role."
            )

        removes_active_owner = (
            membership.role == "owner"
            and membership.is_active
            and (
                (
                    payload.role is not None
                    and payload.role != "owner"
                )
                or payload.is_active is False
            )
        )

        if removes_active_owner:
            await self._ensure_not_last_owner(
                session,
                organization_id=organization_id,
            )

        if payload.role is not None:
            membership.role = payload.role

        if payload.is_active is not None:
            membership.is_active = payload.is_active

        await session.commit()

        refreshed_membership = (
            await organization_membership_repository.get_by_id(
                session,
                membership.id,
            )
        )

        if refreshed_membership is None:
            raise MembershipNotFoundError(
                "The updated membership could not be loaded."
            )

        return refreshed_membership

    async def delete_member(
        self,
        session: AsyncSession,
        *,
        organization_id: UUID,
        membership_id: UUID,
        actor_user_id: UUID,
    ) -> None:
        """Remove a member from an organization."""

        await self.require_roles(
            session,
            organization_id=organization_id,
            user_id=actor_user_id,
            roles={"owner", "admin"},
        )

        membership = await self._get_membership(
            session,
            organization_id=organization_id,
            membership_id=membership_id,
        )

        if (
            membership.role == "owner"
            and membership.is_active
        ):
            await self._ensure_not_last_owner(
                session,
                organization_id=organization_id,
            )

        await organization_membership_repository.delete(
            session,
            membership_id=membership.id,
        )

        await session.commit()

    async def _ensure_organization(
        self,
        session: AsyncSession,
        organization_id: UUID,
    ) -> None:
        """Ensure an organization exists."""

        organization = await organization_repository.get_by_id(
            session,
            organization_id,
        )

        if organization is None:
            raise MembershipOrganizationNotFoundError(
                "Organization was not found."
            )

    async def _get_membership(
        self,
        session: AsyncSession,
        *,
        organization_id: UUID,
        membership_id: UUID,
    ) -> OrganizationMembership:
        """Return a membership belonging to an organization."""

        membership = (
            await organization_membership_repository.get_by_id(
                session,
                membership_id,
            )
        )

        if (
            membership is None
            or membership.organization_id
            != organization_id
        ):
            raise MembershipNotFoundError(
                "Organization membership was not found."
            )

        return membership

    async def _ensure_not_last_owner(
        self,
        session: AsyncSession,
        *,
        organization_id: UUID,
    ) -> None:
        """Prevent removal of the final active owner."""

        owner_count = (
            await organization_membership_repository
            .count_active_owners(
                session,
                organization_id=organization_id,
            )
        )

        if owner_count <= 1:
            raise LastOwnerError(
                "The last active organization owner cannot be removed."
            )


organization_membership_service = (
    OrganizationMembershipService()
)
