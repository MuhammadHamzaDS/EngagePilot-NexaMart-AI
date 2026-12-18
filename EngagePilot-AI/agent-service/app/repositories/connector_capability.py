from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.capability_definition import CapabilityDefinition
from app.models.connector_capability import ConnectorCapability


class ConnectorCapabilityRepository:
    """Provide database operations for connector capabilities."""

    async def create(
        self,
        session: AsyncSession,
        *,
        connector_definition_id: UUID,
        capability_definition_id: UUID,
        implementation_key: str,
        configuration_schema: dict,
    ) -> ConnectorCapability:
        """Create a connector capability without committing."""

        connector_capability = ConnectorCapability(
            connector_definition_id=connector_definition_id,
            capability_definition_id=capability_definition_id,
            implementation_key=implementation_key,
            configuration_schema=configuration_schema,
        )

        session.add(connector_capability)

        await session.flush()

        return connector_capability

    async def get_by_id(
        self,
        session: AsyncSession,
        connector_capability_id: UUID,
    ) -> ConnectorCapability | None:
        """Return one connector capability by UUID."""

        statement = (
            select(ConnectorCapability)
            .options(
                selectinload(
                    ConnectorCapability.capability_definition
                )
            )
            .where(
                ConnectorCapability.id
                == connector_capability_id
            )
        )

        result = await session.execute(statement)

        return result.scalar_one_or_none()

    async def get_by_connector_and_capability(
        self,
        session: AsyncSession,
        *,
        connector_definition_id: UUID,
        capability_definition_id: UUID,
    ) -> ConnectorCapability | None:
        """Return an existing connector-to-capability mapping."""

        statement = select(ConnectorCapability).where(
            ConnectorCapability.connector_definition_id
            == connector_definition_id,
            ConnectorCapability.capability_definition_id
            == capability_definition_id,
        )

        result = await session.execute(statement)

        return result.scalar_one_or_none()

    async def get_by_implementation_key(
        self,
        session: AsyncSession,
        *,
        connector_definition_id: UUID,
        implementation_key: str,
    ) -> ConnectorCapability | None:
        """Return a mapping by its implementation key."""

        statement = select(ConnectorCapability).where(
            ConnectorCapability.connector_definition_id
            == connector_definition_id,
            ConnectorCapability.implementation_key
            == implementation_key,
        )

        result = await session.execute(statement)

        return result.scalar_one_or_none()

    async def list_by_connector(
        self,
        session: AsyncSession,
        *,
        connector_definition_id: UUID,
        limit: int,
        offset: int,
        active_only: bool,
        module_key: str | None,
        search: str | None,
    ) -> list[ConnectorCapability]:
        """Return filtered capabilities supported by a connector."""

        statement = (
            select(ConnectorCapability)
            .join(
                ConnectorCapability.capability_definition
            )
            .options(
                selectinload(
                    ConnectorCapability.capability_definition
                )
            )
            .where(
                ConnectorCapability.connector_definition_id
                == connector_definition_id
            )
        )

        if active_only:
            statement = statement.where(
                ConnectorCapability.is_active.is_(True)
            )

        if module_key is not None:
            statement = statement.where(
                CapabilityDefinition.module_key == module_key
            )

        if search is not None:
            search_pattern = f"%{search}%"

            statement = statement.where(
                or_(
                    ConnectorCapability.implementation_key.ilike(
                        search_pattern
                    ),
                    CapabilityDefinition.key.ilike(
                        search_pattern
                    ),
                    CapabilityDefinition.name.ilike(
                        search_pattern
                    ),
                )
            )

        statement = (
            statement
            .order_by(
                CapabilityDefinition.module_key.asc(),
                CapabilityDefinition.key.asc(),
            )
            .limit(limit)
            .offset(offset)
        )

        result = await session.execute(statement)

        return list(result.scalars().all())

    async def count_by_connector(
        self,
        session: AsyncSession,
        *,
        connector_definition_id: UUID,
        active_only: bool,
        module_key: str | None,
        search: str | None,
    ) -> int:
        """Count filtered connector capabilities."""

        statement = (
            select(func.count(ConnectorCapability.id))
            .join(
                ConnectorCapability.capability_definition
            )
            .where(
                ConnectorCapability.connector_definition_id
                == connector_definition_id
            )
        )

        if active_only:
            statement = statement.where(
                ConnectorCapability.is_active.is_(True)
            )

        if module_key is not None:
            statement = statement.where(
                CapabilityDefinition.module_key == module_key
            )

        if search is not None:
            search_pattern = f"%{search}%"

            statement = statement.where(
                or_(
                    ConnectorCapability.implementation_key.ilike(
                        search_pattern
                    ),
                    CapabilityDefinition.key.ilike(
                        search_pattern
                    ),
                    CapabilityDefinition.name.ilike(
                        search_pattern
                    ),
                )
            )

        result = await session.execute(statement)

        return int(result.scalar_one())


connector_capability_repository = (
    ConnectorCapabilityRepository()
)