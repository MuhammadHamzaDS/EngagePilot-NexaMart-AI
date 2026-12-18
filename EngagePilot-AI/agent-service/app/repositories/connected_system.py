from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.connected_system import ConnectedSystem


class ConnectedSystemRepository:
    """Provide database operations for connected systems."""

    async def create(
        self,
        session: AsyncSession,
        *,
        organization_id: UUID,
        connector_definition_id: UUID,
        name: str,
        external_identifier: str | None,
        base_url: str | None,
        settings: dict,
    ) -> ConnectedSystem:
        """Create a connected system without committing."""

        connected_system = ConnectedSystem(
            organization_id=organization_id,
            connector_definition_id=connector_definition_id,
            name=name,
            external_identifier=external_identifier,
            base_url=base_url,
            settings=settings,
        )

        session.add(connected_system)

        await session.flush()
        await session.refresh(connected_system)

        return connected_system

    async def get_by_id(
        self,
        session: AsyncSession,
        connection_id: UUID,
    ) -> ConnectedSystem | None:
        """Return a connected system by UUID."""

        statement = select(ConnectedSystem).where(
            ConnectedSystem.id == connection_id
        )

        result = await session.execute(statement)

        return result.scalar_one_or_none()

    async def get_by_name(
        self,
        session: AsyncSession,
        *,
        organization_id: UUID,
        name: str,
    ) -> ConnectedSystem | None:
        """Return an organization's connection by name."""

        statement = select(ConnectedSystem).where(
            ConnectedSystem.organization_id == organization_id,
            ConnectedSystem.name == name,
        )

        result = await session.execute(statement)

        return result.scalar_one_or_none()

    async def get_by_connector_and_external_identifier(
        self,
        session: AsyncSession,
        *,
        connector_definition_id: UUID,
        external_identifier: str,
    ) -> ConnectedSystem | None:
        """Return a globally unique external connector identity."""

        statement = select(ConnectedSystem).where(
            ConnectedSystem.connector_definition_id
            == connector_definition_id,
            ConnectedSystem.external_identifier
            == external_identifier,
        )

        result = await session.execute(statement)

        return result.scalar_one_or_none()

    async def get_by_organization_connector_and_base_url(
        self,
        session: AsyncSession,
        *,
        organization_id: UUID,
        connector_definition_id: UUID,
        base_url: str,
    ) -> ConnectedSystem | None:
        """Return an organization's pending connection by base URL."""

        statement = (
            select(ConnectedSystem)
            .where(
                ConnectedSystem.organization_id == organization_id,
                ConnectedSystem.connector_definition_id
                == connector_definition_id,
                ConnectedSystem.base_url == base_url,
            )
            .order_by(ConnectedSystem.created_at.desc())
            .limit(1)
        )

        result = await session.execute(statement)

        return result.scalar_one_or_none()

    async def list_by_organization(
        self,
        session: AsyncSession,
        *,
        organization_id: UUID,
        limit: int,
        offset: int,
        active_only: bool,
        status: str | None,
        connector_definition_id: UUID | None,
    ) -> list[ConnectedSystem]:
        """Return paginated organization connections."""

        statement = select(ConnectedSystem).where(
            ConnectedSystem.organization_id == organization_id
        )

        if active_only:
            statement = statement.where(
                ConnectedSystem.is_active.is_(True)
            )

        if status is not None:
            statement = statement.where(
                ConnectedSystem.status == status
            )

        if connector_definition_id is not None:
            statement = statement.where(
                ConnectedSystem.connector_definition_id
                == connector_definition_id
            )

        statement = (
            statement
            .order_by(ConnectedSystem.created_at.desc())
            .limit(limit)
            .offset(offset)
        )

        result = await session.execute(statement)

        return list(result.scalars().all())

    async def count_by_organization(
        self,
        session: AsyncSession,
        *,
        organization_id: UUID,
        active_only: bool,
        status: str | None,
        connector_definition_id: UUID | None,
    ) -> int:
        """Count organization connections."""

        statement = select(
            func.count(ConnectedSystem.id)
        ).where(
            ConnectedSystem.organization_id == organization_id
        )

        if active_only:
            statement = statement.where(
                ConnectedSystem.is_active.is_(True)
            )

        if status is not None:
            statement = statement.where(
                ConnectedSystem.status == status
            )

        if connector_definition_id is not None:
            statement = statement.where(
                ConnectedSystem.connector_definition_id
                == connector_definition_id
            )

        result = await session.execute(statement)

        return int(result.scalar_one())


connected_system_repository = ConnectedSystemRepository()

