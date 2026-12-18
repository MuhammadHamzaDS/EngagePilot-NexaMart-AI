from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.connector_capability import ConnectorCapability
from app.repositories.capability_definition import (
    capability_definition_repository,
)
from app.repositories.connector_capability import (
    connector_capability_repository,
)
from app.repositories.connector_definition import (
    connector_definition_repository,
)
from app.schemas.connector_capability import (
    ConnectorCapabilityCreate,
    ConnectorCapabilityListResponse,
    ConnectorCapabilityRead,
    ConnectorCapabilityUpdate,
)


class ConnectorCapabilityNotFoundError(Exception):
    """Raised when a connector capability does not exist."""


class ConnectorCapabilityConflictError(Exception):
    """Raised when a conflicting capability mapping exists."""


class ConnectorCapabilityValidationError(Exception):
    """Raised when connector capability validation fails."""


class ConnectorNotFoundForCapabilityError(Exception):
    """Raised when the connector definition does not exist."""


class CapabilityNotFoundForConnectorError(Exception):
    """Raised when the capability definition does not exist."""


class ConnectorCapabilityService:
    """Handle connector capability business rules."""

    async def create(
        self,
        session: AsyncSession,
        *,
        connector_definition_id: UUID,
        payload: ConnectorCapabilityCreate,
    ) -> ConnectorCapability:
        """Map a general capability to a connector."""

        connector = (
            await connector_definition_repository.get_by_id(
                session,
                connector_definition_id,
            )
        )

        if connector is None:
            raise ConnectorNotFoundForCapabilityError(
                "Connector definition was not found."
            )

        if not connector.is_active:
            raise ConnectorCapabilityValidationError(
                "Capabilities cannot be added to an inactive connector."
            )

        capability = (
            await capability_definition_repository.get_by_id(
                session,
                payload.capability_definition_id,
            )
        )

        if capability is None:
            raise CapabilityNotFoundForConnectorError(
                "Capability definition was not found."
            )

        if not capability.is_active:
            raise ConnectorCapabilityValidationError(
                "An inactive capability cannot be mapped."
            )

        existing_mapping = (
            await connector_capability_repository
            .get_by_connector_and_capability(
                session,
                connector_definition_id=connector_definition_id,
                capability_definition_id=(
                    payload.capability_definition_id
                ),
            )
        )

        if existing_mapping is not None:
            raise ConnectorCapabilityConflictError(
                "This capability is already mapped to the connector."
            )

        existing_implementation = (
            await connector_capability_repository
            .get_by_implementation_key(
                session,
                connector_definition_id=connector_definition_id,
                implementation_key=payload.implementation_key,
            )
        )

        if existing_implementation is not None:
            raise ConnectorCapabilityConflictError(
                "This implementation key already exists "
                "for the connector."
            )

        try:
            connector_capability = (
                await connector_capability_repository.create(
                    session,
                    connector_definition_id=connector_definition_id,
                    capability_definition_id=(
                        payload.capability_definition_id
                    ),
                    implementation_key=payload.implementation_key,
                    configuration_schema=(
                        payload.configuration_schema
                    ),
                )
            )

            connector_capability_id = connector_capability.id

            await session.commit()

            created_mapping = (
                await connector_capability_repository.get_by_id(
                    session,
                    connector_capability_id,
                )
            )

            if created_mapping is None:
                raise ConnectorCapabilityNotFoundError(
                    "Created connector capability could not be loaded."
                )

            return created_mapping

        except IntegrityError as exc:
            await session.rollback()

            raise ConnectorCapabilityConflictError(
                "A conflicting connector capability already exists."
            ) from exc

    async def get(
        self,
        session: AsyncSession,
        connector_capability_id: UUID,
    ) -> ConnectorCapability:
        """Return a connector capability or raise an error."""

        connector_capability = (
            await connector_capability_repository.get_by_id(
                session,
                connector_capability_id,
            )
        )

        if connector_capability is None:
            raise ConnectorCapabilityNotFoundError(
                "Connector capability was not found."
            )

        return connector_capability

    async def list_for_connector(
        self,
        session: AsyncSession,
        *,
        connector_definition_id: UUID,
        limit: int,
        offset: int,
        active_only: bool,
        module_key: str | None,
        search: str | None,
    ) -> ConnectorCapabilityListResponse:
        """Return capabilities supported by a connector."""

        connector = (
            await connector_definition_repository.get_by_id(
                session,
                connector_definition_id,
            )
        )

        if connector is None:
            raise ConnectorNotFoundForCapabilityError(
                "Connector definition was not found."
            )

        normalized_module_key = (
            module_key.strip().lower()
            if module_key is not None
            else None
        )

        normalized_search = (
            search.strip()
            if search is not None and search.strip()
            else None
        )

        mappings = (
            await connector_capability_repository.list_by_connector(
                session,
                connector_definition_id=connector_definition_id,
                limit=limit,
                offset=offset,
                active_only=active_only,
                module_key=normalized_module_key,
                search=normalized_search,
            )
        )

        total = (
            await connector_capability_repository
            .count_by_connector(
                session,
                connector_definition_id=connector_definition_id,
                active_only=active_only,
                module_key=normalized_module_key,
                search=normalized_search,
            )
        )

        return ConnectorCapabilityListResponse(
            items=[
                ConnectorCapabilityRead.model_validate(mapping)
                for mapping in mappings
            ],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def update(
        self,
        session: AsyncSession,
        *,
        connector_capability_id: UUID,
        payload: ConnectorCapabilityUpdate,
    ) -> ConnectorCapability:
        """Update a connector capability mapping."""

        connector_capability = await self.get(
            session,
            connector_capability_id,
        )

        update_data = payload.model_dump(
            exclude_unset=True,
        )

        requested_implementation_key = update_data.get(
            "implementation_key"
        )

        if requested_implementation_key is not None:
            existing_mapping = (
                await connector_capability_repository
                .get_by_implementation_key(
                    session,
                    connector_definition_id=(
                        connector_capability.connector_definition_id
                    ),
                    implementation_key=requested_implementation_key,
                )
            )

            if (
                existing_mapping is not None
                and existing_mapping.id
                != connector_capability.id
            ):
                raise ConnectorCapabilityConflictError(
                    "This implementation key already exists "
                    "for the connector."
                )

        for field_name, field_value in update_data.items():
            setattr(
                connector_capability,
                field_name,
                field_value,
            )

        try:
            await session.commit()

            updated_mapping = (
                await connector_capability_repository.get_by_id(
                    session,
                    connector_capability.id,
                )
            )

            if updated_mapping is None:
                raise ConnectorCapabilityNotFoundError(
                    "Updated connector capability could not be loaded."
                )

            return updated_mapping

        except IntegrityError as exc:
            await session.rollback()

            raise ConnectorCapabilityConflictError(
                "Connector capability update could not be completed."
            ) from exc

    async def disable(
        self,
        session: AsyncSession,
        connector_capability_id: UUID,
    ) -> None:
        """Disable a connector capability mapping."""

        connector_capability = await self.get(
            session,
            connector_capability_id,
        )

        connector_capability.is_active = False

        await session.commit()


connector_capability_service = ConnectorCapabilityService()