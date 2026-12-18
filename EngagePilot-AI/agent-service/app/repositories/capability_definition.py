from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.capability_definition import CapabilityDefinition


class CapabilityDefinitionRepository:
    """Provide database operations for capability definitions."""

    async def create(
        self,
        session: AsyncSession,
        *,
        key: str,
        name: str,
        description: str | None,
        module_key: str,
        action_type: str,
        risk_level: str,
        default_execution_mode: str,
    ) -> CapabilityDefinition:
        """Create a capability definition without committing."""

        capability = CapabilityDefinition(
            key=key,
            name=name,
            description=description,
            module_key=module_key,
            action_type=action_type,
            risk_level=risk_level,
            default_execution_mode=default_execution_mode,
        )

        session.add(capability)

        await session.flush()
        await session.refresh(capability)

        return capability

    async def get_by_id(
        self,
        session: AsyncSession,
        capability_id: UUID,
    ) -> CapabilityDefinition | None:
        """Return a capability definition by UUID."""

        statement = select(CapabilityDefinition).where(
            CapabilityDefinition.id == capability_id
        )

        result = await session.execute(statement)

        return result.scalar_one_or_none()

    async def get_by_key(
        self,
        session: AsyncSession,
        key: str,
    ) -> CapabilityDefinition | None:
        """Return a capability definition by unique key."""

        statement = select(CapabilityDefinition).where(
            CapabilityDefinition.key == key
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
        module_key: str | None,
        action_type: str | None,
        risk_level: str | None,
        search: str | None,
    ) -> list[CapabilityDefinition]:
        """Return filtered and paginated capability definitions."""

        statement = select(CapabilityDefinition)

        if active_only:
            statement = statement.where(
                CapabilityDefinition.is_active.is_(True)
            )

        if module_key is not None:
            statement = statement.where(
                CapabilityDefinition.module_key == module_key
            )

        if action_type is not None:
            statement = statement.where(
                CapabilityDefinition.action_type == action_type
            )

        if risk_level is not None:
            statement = statement.where(
                CapabilityDefinition.risk_level == risk_level
            )

        if search is not None:
            search_pattern = f"%{search}%"

            statement = statement.where(
                or_(
                    CapabilityDefinition.key.ilike(
                        search_pattern
                    ),
                    CapabilityDefinition.name.ilike(
                        search_pattern
                    ),
                    CapabilityDefinition.description.ilike(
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

    async def count(
        self,
        session: AsyncSession,
        *,
        active_only: bool,
        module_key: str | None,
        action_type: str | None,
        risk_level: str | None,
        search: str | None,
    ) -> int:
        """Count filtered capability definitions."""

        statement = select(
            func.count(CapabilityDefinition.id)
        )

        if active_only:
            statement = statement.where(
                CapabilityDefinition.is_active.is_(True)
            )

        if module_key is not None:
            statement = statement.where(
                CapabilityDefinition.module_key == module_key
            )

        if action_type is not None:
            statement = statement.where(
                CapabilityDefinition.action_type == action_type
            )

        if risk_level is not None:
            statement = statement.where(
                CapabilityDefinition.risk_level == risk_level
            )

        if search is not None:
            search_pattern = f"%{search}%"

            statement = statement.where(
                or_(
                    CapabilityDefinition.key.ilike(
                        search_pattern
                    ),
                    CapabilityDefinition.name.ilike(
                        search_pattern
                    ),
                    CapabilityDefinition.description.ilike(
                        search_pattern
                    ),
                )
            )

        result = await session.execute(statement)

        return int(result.scalar_one())


capability_definition_repository = (
    CapabilityDefinitionRepository()
)