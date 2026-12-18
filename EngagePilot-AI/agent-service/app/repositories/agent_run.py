from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.agent_run import AgentRun
from app.models.capability_definition import CapabilityDefinition
from app.models.capability_execution import CapabilityExecution
from app.models.conversation_message import ConversationMessage
from app.models.connection_capability_policy import (
    ConnectionCapabilityPolicy,
)


class AgentRunRepository:
    """Provide database operations for agent runs."""

    async def create_routing_run(
        self,
        session: AsyncSession,
        *,
        organization_id: UUID,
        connected_system_id: UUID,
        conversation_id: UUID,
        source_message_id: UUID,
        run_metadata: dict,
    ) -> AgentRun:
        """Create an agent run in routing state."""

        agent_run = AgentRun(
            organization_id=organization_id,
            connected_system_id=connected_system_id,
            conversation_id=conversation_id,
            source_message_id=source_message_id,
            status="routing",
            arguments={},
            run_metadata=run_metadata,
        )

        session.add(agent_run)

        await session.flush()
        await session.refresh(agent_run)

        return agent_run

    async def get_by_id(
        self,
        session: AsyncSession,
        agent_run_id: UUID,
    ) -> AgentRun | None:
        """Return one agent run by UUID."""

        statement = select(
            AgentRun
        ).where(
            AgentRun.id == agent_run_id
        )

        result = await session.execute(statement)

        return result.scalar_one_or_none()

    async def get_by_source_message_id(
        self,
        session: AsyncSession,
        source_message_id: UUID,
    ) -> AgentRun | None:
        """Return the agent run belonging to a source message."""

        statement = select(
            AgentRun
        ).where(
            AgentRun.source_message_id
            == source_message_id
        )

        result = await session.execute(statement)

        return result.scalar_one_or_none()

    async def get_single_pending_customer_confirmation(
        self,
        session: AsyncSession,
        *,
        conversation_id: UUID,
    ) -> AgentRun | None:
        """
        Resolve the actionable run referenced by the latest
        assistant confirmation request.

        Confirmation must bind to the exact prompt the customer is
        answering. Older pending executions in the same conversation
        must not block or steal a confirmation reply.
        """

        latest_message_statement = (
            select(
                ConversationMessage
            )
            .where(
                ConversationMessage.conversation_id
                == conversation_id
            )
            .order_by(
                ConversationMessage.created_at.desc(),
                ConversationMessage.id.desc(),
            )
            .limit(1)
        )

        latest_message_result = await session.execute(
            latest_message_statement
        )

        latest_message = (
            latest_message_result.scalar_one_or_none()
        )

        if latest_message is None:
            return None

        if (
            latest_message.sender_type != "assistant"
            or latest_message.message_type
            != "confirmation_request"
        ):
            return None

        message_metadata = (
            latest_message.message_metadata
            if isinstance(
                latest_message.message_metadata,
                dict,
            )
            else {}
        )

        raw_agent_run_id = message_metadata.get(
            "agent_run_id"
        )
        raw_execution_id = message_metadata.get(
            "capability_execution_id"
        )
        metadata_capability_key = message_metadata.get(
            "capability_key"
        )

        try:
            agent_run_id = UUID(
                str(raw_agent_run_id)
            )
            execution_id = UUID(
                str(raw_execution_id)
            )
        except (TypeError, ValueError):
            return None

        statement = (
            select(
                AgentRun
            )
            .join(
                CapabilityExecution,
                CapabilityExecution.id
                == AgentRun.capability_execution_id,
            )
            .where(
                AgentRun.id == agent_run_id,
                AgentRun.conversation_id
                == conversation_id,
                AgentRun.capability_execution_id
                == execution_id,
                AgentRun.processing_status
                == "awaiting_customer_confirmation",
                CapabilityExecution.id
                == execution_id,
                CapabilityExecution.requested_by_type
                == "customer",
                CapabilityExecution.execution_mode
                == "customer_confirmation",
                CapabilityExecution.status.in_(
                    {
                        "awaiting_customer_confirmation",
                        "ready",
                    }
                ),
            )
        )

        result = await session.execute(
            statement
        )

        pending_run = result.scalar_one_or_none()

        if pending_run is None:
            return None

        if (
            isinstance(
                metadata_capability_key,
                str,
            )
            and metadata_capability_key.strip()
            and pending_run.capability_key
            != metadata_capability_key.strip()
        ):
            return None

        return pending_run


    async def get_single_pending_owner_self_confirmation(
        self,
        session: AsyncSession,
        *,
        conversation_id: UUID,
    ) -> AgentRun | None:
        """
        Resolve the owner action referenced by the latest assistant notice.

        The notice must point to the exact AgentRun and CapabilityExecution.
        Both the new confirmation_request UX and the older approval_request
        notice are accepted so an already-pending owner action can still be
        resumed safely after this upgrade.
        """

        latest_message_statement = (
            select(
                ConversationMessage
            )
            .where(
                ConversationMessage.conversation_id
                == conversation_id
            )
            .order_by(
                ConversationMessage.created_at.desc(),
                ConversationMessage.id.desc(),
            )
            .limit(1)
        )

        latest_message_result = await session.execute(
            latest_message_statement
        )

        latest_message = (
            latest_message_result.scalar_one_or_none()
        )

        if latest_message is None:
            return None

        if (
            latest_message.sender_type != "assistant"
            or latest_message.message_type
            not in {
                "confirmation_request",
                "approval_request",
            }
        ):
            return None

        message_metadata = (
            latest_message.message_metadata
            if isinstance(
                latest_message.message_metadata,
                dict,
            )
            else {}
        )

        raw_agent_run_id = message_metadata.get(
            "agent_run_id"
        )
        raw_execution_id = message_metadata.get(
            "capability_execution_id"
        )
        metadata_capability_key = message_metadata.get(
            "capability_key"
        )

        try:
            agent_run_id = UUID(
                str(raw_agent_run_id)
            )
            execution_id = UUID(
                str(raw_execution_id)
            )
        except (TypeError, ValueError):
            return None

        statement = (
            select(
                AgentRun
            )
            .join(
                CapabilityExecution,
                CapabilityExecution.id
                == AgentRun.capability_execution_id,
            )
            .where(
                AgentRun.id == agent_run_id,
                AgentRun.conversation_id
                == conversation_id,
                AgentRun.capability_execution_id
                == execution_id,
                AgentRun.processing_status
                == "awaiting_owner_approval",
                CapabilityExecution.id
                == execution_id,
                CapabilityExecution.requested_by_type
                == "owner",
                CapabilityExecution.execution_mode
                == "owner_approval",
                CapabilityExecution.status.in_(
                    {
                        "awaiting_owner_approval",
                        "ready",
                    }
                ),
            )
        )

        result = await session.execute(
            statement
        )

        pending_run = result.scalar_one_or_none()

        if pending_run is None:
            return None

        if (
            isinstance(
                metadata_capability_key,
                str,
            )
            and metadata_capability_key.strip()
            and pending_run.capability_key
            != metadata_capability_key.strip()
        ):
            return None

        return pending_run

    async def list_available_capability_keys(
        self,
        session: AsyncSession,
        *,
        connected_system_id: UUID,
    ) -> list[str]:
        """
        Return enabled capability keys for a connection.

        Execution permissions are still rechecked later by the
        capability-access guard.
        """

        connection_column = getattr(
            ConnectionCapabilityPolicy,
            "connected_system_id",
            None,
        )

        if connection_column is None:
            connection_column = getattr(
                ConnectionCapabilityPolicy,
                "connection_id",
            )

        statement = (
            select(
                CapabilityDefinition.key
            )
            .join(
                ConnectionCapabilityPolicy,
                (
                    ConnectionCapabilityPolicy
                    .capability_definition_id
                    == CapabilityDefinition.id
                ),
            )
            .where(
                connection_column
                == connected_system_id,
                ConnectionCapabilityPolicy.is_enabled.is_(True),
                (
                    ConnectionCapabilityPolicy.execution_mode
                    != "disabled"
                ),
                CapabilityDefinition.is_active.is_(True),
            )
            .order_by(
                CapabilityDefinition.key.asc()
            )
        )

        result = await session.execute(statement)

        capability_keys = {
            capability_key
            for capability_key in result.scalars().all()
            if capability_key
        }

        return sorted(capability_keys)


agent_run_repository = AgentRunRepository()