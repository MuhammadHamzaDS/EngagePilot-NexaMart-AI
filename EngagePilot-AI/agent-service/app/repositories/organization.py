from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.organization import Organization
from app.models.organization_membership import OrganizationMembership


class OrganizationRepository:
    """Provide database operations for organizations."""

    async def create(
        self,
        session: AsyncSession,
        *,
        name: str,
        slug: str,
    ) -> Organization:
        """Create an organization without committing."""

        organization = Organization(
            name=name,
            slug=slug,
        )

        session.add(organization)
        await session.flush()
        await session.refresh(organization)

        return organization

    async def get_by_id(
        self,
        session: AsyncSession,
        organization_id: UUID,
    ) -> Organization | None:
        """Return an organization by its UUID."""

        statement = select(Organization).where(
            Organization.id == organization_id
        )

        result = await session.execute(statement)

        return result.scalar_one_or_none()

    async def get_by_slug(
        self,
        session: AsyncSession,
        slug: str,
    ) -> Organization | None:
        """Return an organization by its slug."""

        statement = select(Organization).where(
            Organization.slug == slug
        )

        result = await session.execute(statement)

        return result.scalar_one_or_none()

    async def list(
        self,
        session: AsyncSession,
        *,
        limit: int,
        offset: int,
        user_id: UUID | None = None,
    ) -> list[Organization]:
        """Return a paginated organization list."""

        statement = (
            select(Organization)
            .order_by(Organization.created_at.desc())
            .limit(limit)
            .offset(offset)
        )

        if user_id is not None:
            statement = statement.join(OrganizationMembership).where(
                OrganizationMembership.user_id == user_id,
                OrganizationMembership.is_active.is_(True),
            )

        result = await session.execute(statement)

        return list(result.scalars().all())

    async def count(
        self,
        session: AsyncSession,
        user_id: UUID | None = None,
    ) -> int:
        """Return the total number of organizations visible to the user."""

        statement = select(
            func.count(Organization.id)
        )

        if user_id is not None:
            statement = statement.join(OrganizationMembership).where(
                OrganizationMembership.user_id == user_id,
                OrganizationMembership.is_active.is_(True),
            )

        result = await session.execute(statement)

        return int(result.scalar_one())


organization_repository = OrganizationRepository()