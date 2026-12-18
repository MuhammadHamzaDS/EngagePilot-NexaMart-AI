from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.connector_definition import ConnectorDefinition
from app.repositories.connector_definition import (
    connector_definition_repository,
)
from app.schemas.connector_definition import (
    ConnectorDefinitionCreate,
    ConnectorDefinitionListResponse,
    ConnectorDefinitionRead,
    ConnectorDefinitionUpdate,
)


class ConnectorDefinitionNotFoundError(Exception):
    """Raised when a connector definition does not exist."""


class ConnectorDefinitionConflictError(Exception):
    """Raised when a connector key already exists."""


class ConnectorDefinitionService:
    """Handle connector definition business rules."""

    async def create(
        self,
        session: AsyncSession,
        payload: ConnectorDefinitionCreate,
    ) -> ConnectorDefinition:
        """Create a supported connector definition."""

        existing_connector = (
            await connector_definition_repository.get_by_key(
                session,
                payload.key,
            )
        )

        if existing_connector is not None:
            raise ConnectorDefinitionConflictError(
                "A connector with this key already exists."
            )

        try:
            connector = (
                await connector_definition_repository.create(
                    session,
                    key=payload.key,
                    name=payload.name,
                    description=payload.description,
                    connector_type=payload.connector_type,
                    version=payload.version,
                )
            )

            await session.commit()
            await session.refresh(connector)

            return connector

        except IntegrityError as exc:
            await session.rollback()

            raise ConnectorDefinitionConflictError(
                "A connector with this key already exists."
            ) from exc

    async def get(
        self,
        session: AsyncSession,
        connector_id: UUID,
    ) -> ConnectorDefinition:
        """Return a connector definition or raise an error."""

        connector = (
            await connector_definition_repository.get_by_id(
                session,
                connector_id,
            )
        )

        if connector is None:
            raise ConnectorDefinitionNotFoundError(
                "Connector definition was not found."
            )

        return connector

    async def list(
        self,
        session: AsyncSession,
        *,
        limit: int,
        offset: int,
        active_only: bool,
    ) -> ConnectorDefinitionListResponse:
        """Return paginated connector definitions."""

        connectors = (
            await connector_definition_repository.list(
                session,
                limit=limit,
                offset=offset,
                active_only=active_only,
            )
        )

        total = await connector_definition_repository.count(
            session,
            active_only=active_only,
        )

        return ConnectorDefinitionListResponse(
            items=[
                ConnectorDefinitionRead.model_validate(
                    connector
                )
                for connector in connectors
            ],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def update(
        self,
        session: AsyncSession,
        connector_id: UUID,
        payload: ConnectorDefinitionUpdate,
    ) -> ConnectorDefinition:
        """Update a connector definition."""

        connector = await self.get(
            session,
            connector_id,
        )

        update_data = payload.model_dump(
            exclude_unset=True,
        )

        for field_name, field_value in update_data.items():
            setattr(
                connector,
                field_name,
                field_value,
            )

        await session.commit()
        await session.refresh(connector)

        return connector


connector_definition_service = ConnectorDefinitionService()