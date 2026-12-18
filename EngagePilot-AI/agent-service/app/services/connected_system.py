from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.connected_system import ConnectedSystem
from app.repositories.connected_system import (
    connected_system_repository,
)
from app.repositories.connector_definition import (
    connector_definition_repository,
)
from app.repositories.organization import (
    organization_repository,
)
from app.schemas.connected_system import (
    ConnectedSystemCreate,
    ConnectedSystemListResponse,
    ConnectedSystemRead,
    ConnectedSystemUpdate,
)


class ConnectedSystemNotFoundError(Exception):
    """Raised when a connected system does not exist."""


class ConnectedSystemConflictError(Exception):
    """Raised when a conflicting connection already exists."""


class ConnectedSystemValidationError(Exception):
    """Raised when connection validation fails."""


class OrganizationNotFoundForConnectionError(Exception):
    """Raised when the requested organization does not exist."""


class ConnectorNotFoundForConnectionError(Exception):
    """Raised when the requested connector does not exist."""


class ConnectedSystemService:
    """Handle connected-system business rules."""

    @staticmethod
    def normalize_base_url(
        base_url: object | None,
    ) -> str | None:
        """Convert an optional URL into a normalized string."""

        if base_url is None:
            return None

        return str(base_url).rstrip("/")

    async def create(
        self,
        session: AsyncSession,
        *,
        organization_id: UUID,
        payload: ConnectedSystemCreate,
    ) -> ConnectedSystem:
        """Validate and create a connected system."""

        organization = await organization_repository.get_by_id(
            session,
            organization_id,
        )

        if organization is None:
            raise OrganizationNotFoundForConnectionError(
                "Organization was not found."
            )

        if not organization.is_active:
            raise ConnectedSystemValidationError(
                "Inactive organizations cannot connect systems."
            )

        connector = (
            await connector_definition_repository.get_by_id(
                session,
                payload.connector_definition_id,
            )
        )

        if connector is None:
            raise ConnectorNotFoundForConnectionError(
                "Connector definition was not found."
            )

        if not connector.is_active:
            raise ConnectedSystemValidationError(
                "This connector is currently unavailable."
            )

        existing_connection = (
            await connected_system_repository.get_by_name(
                session,
                organization_id=organization_id,
                name=payload.name,
            )
        )

        if existing_connection is not None:
            raise ConnectedSystemConflictError(
                "A connection with this name already exists "
                "for this organization."
            )

        try:
            connected_system = (
                await connected_system_repository.create(
                    session,
                    organization_id=organization_id,
                    connector_definition_id=(
                        payload.connector_definition_id
                    ),
                    name=payload.name,
                    external_identifier=(
                        payload.external_identifier
                    ),
                    base_url=self.normalize_base_url(
                        payload.base_url
                    ),
                    settings=payload.settings,
                )
            )

            await session.commit()
            await session.refresh(connected_system)

            return connected_system

        except IntegrityError as exc:
            await session.rollback()

            raise ConnectedSystemConflictError(
                "A conflicting connected system already exists."
            ) from exc

    async def get(
        self,
        session: AsyncSession,
        connection_id: UUID,
    ) -> ConnectedSystem:
        """Return a connected system or raise an error."""

        connected_system = (
            await connected_system_repository.get_by_id(
                session,
                connection_id,
            )
        )

        if connected_system is None:
            raise ConnectedSystemNotFoundError(
                "Connected system was not found."
            )

        return connected_system

    async def list_for_organization(
        self,
        session: AsyncSession,
        *,
        organization_id: UUID,
        limit: int,
        offset: int,
        active_only: bool,
        status: str | None,
        connector_definition_id: UUID | None,
    ) -> ConnectedSystemListResponse:
        """Return an organization's connected systems."""

        organization = await organization_repository.get_by_id(
            session,
            organization_id,
        )

        if organization is None:
            raise OrganizationNotFoundForConnectionError(
                "Organization was not found."
            )

        connected_systems = (
            await connected_system_repository.list_by_organization(
                session,
                organization_id=organization_id,
                limit=limit,
                offset=offset,
                active_only=active_only,
                status=status,
                connector_definition_id=(
                    connector_definition_id
                ),
            )
        )

        total = (
            await connected_system_repository.count_by_organization(
                session,
                organization_id=organization_id,
                active_only=active_only,
                status=status,
                connector_definition_id=(
                    connector_definition_id
                ),
            )
        )

        return ConnectedSystemListResponse(
            items=[
                ConnectedSystemRead.model_validate(
                    connected_system
                )
                for connected_system in connected_systems
            ],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def update(
        self,
        session: AsyncSession,
        *,
        connection_id: UUID,
        payload: ConnectedSystemUpdate,
    ) -> ConnectedSystem:
        """Update a connected system."""

        connected_system = await self.get(
            session,
            connection_id,
        )

        update_data = payload.model_dump(
            exclude_unset=True,
        )

        if "base_url" in update_data:
            update_data["base_url"] = self.normalize_base_url(
                update_data["base_url"]
            )

        if "name" in update_data:
            existing_connection = (
                await connected_system_repository.get_by_name(
                    session,
                    organization_id=(
                        connected_system.organization_id
                    ),
                    name=update_data["name"],
                )
            )

            if (
                existing_connection is not None
                and existing_connection.id
                != connected_system.id
            ):
                raise ConnectedSystemConflictError(
                    "A connection with this name already exists."
                )

        for field_name, field_value in update_data.items():
            setattr(
                connected_system,
                field_name,
                field_value,
            )

        try:
            await session.commit()
            await session.refresh(connected_system)

            return connected_system

        except IntegrityError as exc:
            await session.rollback()

            raise ConnectedSystemConflictError(
                "A conflicting connected system already exists."
            ) from exc

    async def disconnect(
        self,
        session: AsyncSession,
        connection_id: UUID,
    ) -> None:
        """Soft-disconnect a connected system."""

        connected_system = await self.get(
            session,
            connection_id,
        )

        connected_system.status = "disabled"
        connected_system.is_active = False

        await session.commit()


connected_system_service = ConnectedSystemService()