from collections.abc import Collection
from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.organization_membership import (
    OrganizationMembership,
)


class OrganizationMembershipRepository:
    """Provide database operations for organization memberships."""

    async def create(
        self,
        session: AsyncSession,
        *,
        organization_id: UUID,
        user_id: UUID,
        role: str,
    ) -> OrganizationMembership:
        """Create a membership without committing."""

        membership = OrganizationMembership(
            organization_id=organization_id,
            user_id=user_id,
            role=role,
        )

        session.add(membership)
        await session.flush()

        created_membership = await self.get_by_id(
            session,
            membership.id,
        )

        if created_membership is None:
            raise RuntimeError(
                "The organization membership could not be loaded."
            )

        return created_membership

    async def get_by_id(
        self,
        session: AsyncSession,
        membership_id: UUID,
    ) -> OrganizationMembership | None:
        """Return a membership with its user."""

        statement = (
            select(OrganizationMembership)
            .options(
                selectinload(
                    OrganizationMembership.user
                )
            )
            .where(
                OrganizationMembership.id
                == membership_id
            )
        )

        result = await session.execute(statement)

        return result.scalar_one_or_none()

    async def get_by_organization_and_user(
        self,
        session: AsyncSession,
        *,
        organization_id: UUID,
        user_id: UUID,
    ) -> OrganizationMembership | None:
        """Return one membership for an organization and user."""

        statement = (
            select(OrganizationMembership)
            .options(
                selectinload(
                    OrganizationMembership.user
                )
            )
            .where(
                OrganizationMembership.organization_id
                == organization_id,
                OrganizationMembership.user_id == user_id,
            )
        )

        result = await session.execute(statement)

        return result.scalar_one_or_none()

    async def list_by_organization(
        self,
        session: AsyncSession,
        *,
        organization_id: UUID,
        offset: int,
        limit: int,
    ) -> list[OrganizationMembership]:
        """Return organization members with user information."""

        statement = (
            select(OrganizationMembership)
            .options(
                selectinload(
                    OrganizationMembership.user
                )
            )
            .where(
                OrganizationMembership.organization_id
                == organization_id
            )
            .order_by(
                OrganizationMembership.created_at.asc()
            )
            .offset(offset)
            .limit(limit)
        )

        result = await session.execute(statement)

        return list(result.scalars().all())

    async def list_active_by_user(
        self,
        session: AsyncSession,
        *,
        user_id: UUID,
    ) -> list[OrganizationMembership]:
        """Return active memberships belonging to a user."""

        statement = (
            select(OrganizationMembership)
            .where(
                OrganizationMembership.user_id == user_id,
                OrganizationMembership.is_active.is_(True),
            )
            .order_by(
                OrganizationMembership.created_at.asc()
            )
        )

        result = await session.execute(statement)

        return list(result.scalars().all())

    async def count_active_owners(
        self,
        session: AsyncSession,
        *,
        organization_id: UUID,
    ) -> int:
        """Return the active owner count for an organization."""

        statement = select(
            func.count(OrganizationMembership.id)
        ).where(
            OrganizationMembership.organization_id
            == organization_id,
            OrganizationMembership.role == "owner",
            OrganizationMembership.is_active.is_(True),
        )

        result = await session.execute(statement)

        return int(result.scalar_one())

    async def delete(
        self,
        session: AsyncSession,
        *,
        membership_id: UUID,
    ) -> None:
        """Delete a membership without committing."""

        await session.execute(
            delete(OrganizationMembership).where(
                OrganizationMembership.id
                == membership_id
            )
        )

    async def user_has_any_role(
        self,
        session: AsyncSession,
        *,
        organization_id: UUID,
        user_id: UUID,
        roles: Collection[str],
    ) -> bool:
        """Return whether a user has one active required role."""

        statement = select(
            OrganizationMembership.id
        ).where(
            OrganizationMembership.organization_id
            == organization_id,
            OrganizationMembership.user_id == user_id,
            OrganizationMembership.role.in_(roles),
            OrganizationMembership.is_active.is_(True),
        )

        result = await session.execute(statement)

        return result.scalar_one_or_none() is not None


organization_membership_repository = (
    OrganizationMembershipRepository()
)
