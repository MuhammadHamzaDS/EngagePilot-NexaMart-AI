from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.capability_definition import CapabilityDefinition
from app.models.connection_capability_policy import (
    ConnectionCapabilityPolicy,
)


class ConnectionCapabilityPolicyRepository:
    """Provide database operations for connection capability policies."""

    async def create(
        self,
        session: AsyncSession,
        *,
        connected_system_id: UUID,
        capability_definition_id: UUID,
        is_enabled: bool = False,
        execution_mode: str = "disabled",
        settings: dict | None = None,
    ) -> ConnectionCapabilityPolicy:
        """Create a connection capability policy without committing."""

        policy = ConnectionCapabilityPolicy(
            connected_system_id=connected_system_id,
            capability_definition_id=capability_definition_id,
            is_enabled=is_enabled,
            execution_mode=execution_mode,
            settings=settings or {},
        )

        session.add(policy)

        await session.flush()

        return policy

    async def get_by_connection_and_capability(
        self,
        session: AsyncSession,
        *,
        connected_system_id: UUID,
        capability_definition_id: UUID,
    ) -> ConnectionCapabilityPolicy | None:
        """Return one policy using its connection and capability."""

        statement = (
            select(ConnectionCapabilityPolicy)
            .options(
                selectinload(
                    ConnectionCapabilityPolicy.capability_definition
                )
            )
            .where(
                ConnectionCapabilityPolicy.connected_system_id
                == connected_system_id,
                ConnectionCapabilityPolicy.capability_definition_id
                == capability_definition_id,
            )
        )

        result = await session.execute(statement)

        return result.scalar_one_or_none()

    async def existing_capability_ids(
        self,
        session: AsyncSession,
        *,
        connected_system_id: UUID,
    ) -> set[UUID]:
        """Return capability IDs that already have policies."""

        statement = select(
            ConnectionCapabilityPolicy.capability_definition_id
        ).where(
            ConnectionCapabilityPolicy.connected_system_id
            == connected_system_id
        )

        result = await session.execute(statement)

        return set(result.scalars().all())

    async def list_by_connection(
        self,
        session: AsyncSession,
        *,
        connected_system_id: UUID,
        limit: int,
        offset: int,
        enabled_only: bool,
        module_key: str | None,
    ) -> list[ConnectionCapabilityPolicy]:
        """Return filtered policies for one connected system."""

        statement = (
            select(ConnectionCapabilityPolicy)
            .join(
                ConnectionCapabilityPolicy.capability_definition
            )
            .options(
                selectinload(
                    ConnectionCapabilityPolicy.capability_definition
                )
            )
            .where(
                ConnectionCapabilityPolicy.connected_system_id
                == connected_system_id
            )
        )

        if enabled_only:
            statement = statement.where(
                ConnectionCapabilityPolicy.is_enabled.is_(True)
            )

        if module_key is not None:
            statement = statement.where(
                CapabilityDefinition.module_key == module_key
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

    async def count_by_connection(
        self,
        session: AsyncSession,
        *,
        connected_system_id: UUID,
        enabled_only: bool,
        module_key: str | None,
    ) -> int:
        """Count filtered policies for one connected system."""

        statement = (
            select(
                func.count(ConnectionCapabilityPolicy.id)
            )
            .join(
                ConnectionCapabilityPolicy.capability_definition
            )
            .where(
                ConnectionCapabilityPolicy.connected_system_id
                == connected_system_id
            )
        )

        if enabled_only:
            statement = statement.where(
                ConnectionCapabilityPolicy.is_enabled.is_(True)
            )

        if module_key is not None:
            statement = statement.where(
                CapabilityDefinition.module_key == module_key
            )

        result = await session.execute(statement)

        return int(result.scalar_one())


connection_capability_policy_repository = (
    ConnectionCapabilityPolicyRepository()
)