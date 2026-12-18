from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.capability_execution import CapabilityExecution


class CapabilityExecutionRepository:
    """Provide database operations for capability executions."""

    async def create(
        self,
        session: AsyncSession,
        *,
        organization_id: UUID,
        connected_system_id: UUID,
        capability_definition_id: UUID,
        requested_by_type: str,
        requested_by_id: str | None,
        status: str,
        access_decision: str,
        execution_mode: str,
        access_reason: str,
        input_payload: dict,
        idempotency_key: str | None,
    ) -> CapabilityExecution:
        """Create an execution record without committing."""

        execution = CapabilityExecution(
            organization_id=organization_id,
            connected_system_id=connected_system_id,
            capability_definition_id=capability_definition_id,
            requested_by_type=requested_by_type,
            requested_by_id=requested_by_id,
            status=status,
            access_decision=access_decision,
            execution_mode=execution_mode,
            access_reason=access_reason,
            input_payload=input_payload,
            idempotency_key=idempotency_key,
        )

        session.add(execution)

        await session.flush()
        await session.refresh(execution)

        return execution

    async def get_by_id(
        self,
        session: AsyncSession,
        execution_id: UUID,
    ) -> CapabilityExecution | None:
        """Return one execution by UUID."""

        statement = select(CapabilityExecution).where(
            CapabilityExecution.id == execution_id
        )

        result = await session.execute(statement)

        return result.scalar_one_or_none()

    async def get_by_idempotency_key(
        self,
        session: AsyncSession,
        *,
        connected_system_id: UUID,
        idempotency_key: str,
    ) -> CapabilityExecution | None:
        """Return an execution by its idempotency key."""

        statement = select(CapabilityExecution).where(
            CapabilityExecution.connected_system_id
            == connected_system_id,
            CapabilityExecution.idempotency_key
            == idempotency_key,
        )

        result = await session.execute(statement)

        return result.scalar_one_or_none()


capability_execution_repository = (
    CapabilityExecutionRepository()
)