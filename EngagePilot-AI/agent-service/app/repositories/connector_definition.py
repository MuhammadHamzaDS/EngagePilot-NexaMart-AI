from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.connector_definition import ConnectorDefinition


class ConnectorDefinitionRepository:
    """Provide database operations for connector definitions."""

    async def create(
        self,
        session: AsyncSession,
        *,
        key: str,
        name: str,
        description: str | None,
        connector_type: str,
        version: str,
    ) -> ConnectorDefinition:
        """Create a connector definition without committing."""

        connector = ConnectorDefinition(
            key=key,
            name=name,
            description=description,
            connector_type=connector_type,
            version=version,
        )

        session.add(connector)
        await session.flush()
        await session.refresh(connector)

        return connector

    async def get_by_id(
        self,
        session: AsyncSession,
        connector_id: UUID,
    ) -> ConnectorDefinition | None:
        """Return a connector definition by UUID."""

        statement = select(ConnectorDefinition).where(
            ConnectorDefinition.id == connector_id
        )

        result = await session.execute(statement)

        return result.scalar_one_or_none()

    async def get_by_key(
        self,
        session: AsyncSession,
        key: str,
    ) -> ConnectorDefinition | None:
        """Return a connector definition by unique key."""

        statement = select(ConnectorDefinition).where(
            ConnectorDefinition.key == key
        )

        result = await session.execute(statement)

        return result.scalar_one_or_none()

    async def list(
        self,
        session: AsyncSession,
        *,
        limit: int,
        offset: int,
        active_only: bool,
    ) -> list[ConnectorDefinition]:
        """Return paginated connector definitions."""

        statement = select(ConnectorDefinition)

        if active_only:
            statement = statement.where(
                ConnectorDefinition.is_active.is_(True)
            )

        statement = (
            statement
            .order_by(ConnectorDefinition.name.asc())
            .limit(limit)
            .offset(offset)
        )

        result = await session.execute(statement)

        return list(result.scalars().all())

    async def count(
        self,
        session: AsyncSession,
        *,
        active_only: bool,
    ) -> int:
        """Count connector definitions."""

        statement = select(
            func.count(ConnectorDefinition.id)
        )

        if active_only:
            statement = statement.where(
                ConnectorDefinition.is_active.is_(True)
            )

        result = await session.execute(statement)

        return int(result.scalar_one())


connector_definition_repository = ConnectorDefinitionRepository()