from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.slug import create_slug
from app.models.organization import Organization
from app.repositories.organization import organization_repository
from app.repositories.organization_membership import organization_membership_repository
from app.schemas.organization import (
    OrganizationCreate,
    OrganizationListResponse,
    OrganizationRead,
    OrganizationUpdate,
)


class OrganizationNotFoundError(Exception):
    """Raised when an organization does not exist."""


class OrganizationSlugConflictError(Exception):
    """Raised when an organization slug already exists."""


class OrganizationService:
    """Handle organization business rules."""

    async def create(
        self,
        session: AsyncSession,
        payload: OrganizationCreate,
        *,
        owner_user_id: UUID,
    ) -> Organization:
        """Validate and create an organization."""

        slug = create_slug(
            payload.slug or payload.name
        )

        existing_organization = (
            await organization_repository.get_by_slug(
                session,
                slug,
            )
        )

        if existing_organization is not None:
            raise OrganizationSlugConflictError(
                "An organization with this slug already exists."
            )

        try:
            organization = (
                await organization_repository.create(
                    session,
                    name=payload.name,
                    slug=slug,
                )
            )

            # Create ownership in the same transaction as the organization.
            # A public/unowned organization must never be created here.
            await organization_membership_repository.create(
                session,
                organization_id=organization.id,
                user_id=owner_user_id,
                role="owner",
            )

            await session.commit()
            await session.refresh(organization)

            return organization

        except IntegrityError as exc:
            await session.rollback()

            raise OrganizationSlugConflictError(
                "An organization with this slug already exists."
            ) from exc

    async def get(
        self,
        session: AsyncSession,
        organization_id: UUID,
    ) -> Organization:
        """Return an organization or raise an error."""

        organization = (
            await organization_repository.get_by_id(
                session,
                organization_id,
            )
        )

        if organization is None:
            raise OrganizationNotFoundError(
                "Organization was not found."
            )

        return organization

    async def list(
        self,
        session: AsyncSession,
        *,
        limit: int,
        offset: int,
        user_id: UUID | None = None,
    ) -> OrganizationListResponse:
        """Return paginated organizations."""

        organizations = await organization_repository.list(
            session,
            limit=limit,
            offset=offset,
            user_id=user_id,
        )

        total = await organization_repository.count(
            session, user_id=user_id,
        )

        return OrganizationListResponse(
            items=[
                OrganizationRead.model_validate(
                    organization
                )
                for organization in organizations
            ],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def update(
        self,
        session: AsyncSession,
        organization_id: UUID,
        payload: OrganizationUpdate,
    ) -> Organization:
        """Update an existing organization."""

        organization = await self.get(
            session,
            organization_id,
        )

        update_data = payload.model_dump(
            exclude_unset=True,
        )

        if "slug" in update_data:
            requested_slug = update_data.pop("slug")

            if requested_slug is not None:
                normalized_slug = create_slug(
                    requested_slug
                )

                existing_organization = (
                    await organization_repository.get_by_slug(
                        session,
                        normalized_slug,
                    )
                )

                if (
                    existing_organization is not None
                    and existing_organization.id
                    != organization.id
                ):
                    raise OrganizationSlugConflictError(
                        "An organization with this slug "
                        "already exists."
                    )

                organization.slug = normalized_slug

        for field_name, field_value in update_data.items():
            if field_value is not None:
                setattr(
                    organization,
                    field_name,
                    field_value,
                )

        try:
            await session.commit()
            await session.refresh(organization)

            return organization

        except IntegrityError as exc:
            await session.rollback()

            raise OrganizationSlugConflictError(
                "An organization with this slug already exists."
            ) from exc


organization_service = OrganizationService()