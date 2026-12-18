from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.capabilities import (
    capability_handler_registry,
)
from app.capabilities.exceptions import (
    CapabilityHandlerError,
)
from app.connectors import (
    connector_adapter_registry,
)
from app.models.capability_execution import (
    CapabilityExecution,
)
from app.repositories.capability_definition import (
    capability_definition_repository,
)
from app.repositories.capability_execution import (
    capability_execution_repository,
)
from app.repositories.connected_system import (
    connected_system_repository,
)
from app.repositories.connection_capability_policy import (
    connection_capability_policy_repository,
)
from app.repositories.connector_capability import (
    connector_capability_repository,
)
from app.repositories.connector_definition import (
    connector_definition_repository,
)
from app.schemas.capability_access import (
    CapabilityAccessRequest,
)
from app.schemas.capability_execution import (
    CapabilityExecutionCancel,
    CapabilityExecutionPrepare,
)
from app.services.capability_access import (
    CapabilityNotFoundForAccessError,
    ConnectionNotFoundForAccessError,
    capability_access_service,
)
from app.services.capability_argument_resolution import (
    CapabilityArgumentResolutionError,
    capability_argument_resolver,
)
from app.services.connection_credential import (
    ConnectionCredentialNotFoundError,
    ConnectionCredentialUnavailableError,
    connection_credential_service,
)


class CapabilityExecutionNotFoundError(Exception):
    """Raised when a capability execution does not exist."""


class CapabilityExecutionConnectionNotFoundError(Exception):
    """Raised when the connected system does not exist."""


class CapabilityExecutionCapabilityNotFoundError(Exception):
    """Raised when the capability definition does not exist."""


class CapabilityExecutionConflictError(Exception):
    """Raised when an execution operation is invalid."""


class CapabilityExecutionValidationError(Exception):
    """Raised when execution validation fails."""


class CapabilityExecutionService:
    """Prepare and manage capability executions."""

    @staticmethod
    def resolve_execution_status(
        access_decision: str,
    ) -> str:
        """Convert an access decision into an execution status."""

        status_mapping = {
            "execute_directly": "ready",
            "customer_confirmation_required": (
                "awaiting_customer_confirmation"
            ),
            "owner_approval_required": (
                "awaiting_owner_approval"
            ),
            "blocked": "blocked",
        }

        return status_mapping.get(
            access_decision,
            "blocked",
        )

    async def prepare(
        self,
        session: AsyncSession,
        payload: CapabilityExecutionPrepare,
    ) -> CapabilityExecution:
        """
        Evaluate permissions, resolve trusted arguments and
        create an execution record.
        """

        if payload.idempotency_key is not None:
            existing_execution = (
                await capability_execution_repository
                .get_by_idempotency_key(
                    session,
                    connected_system_id=(
                        payload.connection_id
                    ),
                    idempotency_key=(
                        payload.idempotency_key
                    ),
                )
            )

            if existing_execution is not None:
                return existing_execution

        try:
            access_result = (
                await capability_access_service.evaluate(
                    session,
                    CapabilityAccessRequest(
                        connection_id=(
                            payload.connection_id
                        ),
                        capability_key=(
                            payload.capability_key
                        ),
                        context=(
                            payload.input_payload
                        ),
                    ),
                )
            )

        except ConnectionNotFoundForAccessError as exc:
            raise (
                CapabilityExecutionConnectionNotFoundError(
                    str(exc)
                )
            ) from exc

        except CapabilityNotFoundForAccessError as exc:
            raise (
                CapabilityExecutionCapabilityNotFoundError(
                    str(exc)
                )
            ) from exc

        connection = (
            await connected_system_repository.get_by_id(
                session,
                payload.connection_id,
            )
        )

        if connection is None:
            raise CapabilityExecutionConnectionNotFoundError(
                "Connected system was not found."
            )

        resolved_input_payload = dict(
            payload.input_payload
        )

        if access_result.decision != "blocked":
            try:
                resolved_input_payload = (
                    await capability_argument_resolver.resolve(
                        session,
                        connection_id=(
                            connection.id
                        ),
                        capability_key=(
                            payload.capability_key
                        ),
                        input_payload=(
                            payload.input_payload
                        ),
                        requested_by_type=(
                            payload.requested_by_type
                        ),
                        requested_by_id=(
                            payload.requested_by_id
                        ),
                    )
                )

            except CapabilityArgumentResolutionError as exc:
                raise CapabilityExecutionValidationError(
                    str(exc)
                ) from exc

        execution_status = (
            self.resolve_execution_status(
                access_result.decision
            )
        )

        try:
            execution = (
                await capability_execution_repository.create(
                    session,
                    organization_id=(
                        connection.organization_id
                    ),
                    connected_system_id=(
                        connection.id
                    ),
                    capability_definition_id=(
                        access_result
                        .capability_definition_id
                    ),
                    requested_by_type=(
                        payload.requested_by_type
                    ),
                    requested_by_id=(
                        payload.requested_by_id
                    ),
                    status=execution_status,
                    access_decision=(
                        access_result.decision
                    ),
                    execution_mode=(
                        access_result.execution_mode
                    ),
                    access_reason=(
                        access_result.reason
                    ),
                    input_payload=(
                        resolved_input_payload
                    ),
                    idempotency_key=(
                        payload.idempotency_key
                    ),
                )
            )

            await session.commit()
            await session.refresh(
                execution
            )

            return execution

        except IntegrityError as exc:
            await session.rollback()

            if payload.idempotency_key is not None:
                existing_execution = (
                    await capability_execution_repository
                    .get_by_idempotency_key(
                        session,
                        connected_system_id=(
                            payload.connection_id
                        ),
                        idempotency_key=(
                            payload.idempotency_key
                        ),
                    )
                )

                if existing_execution is not None:
                    return existing_execution

            raise CapabilityExecutionConflictError(
                "Capability execution could not be created."
            ) from exc

    async def get(
        self,
        session: AsyncSession,
        execution_id: UUID,
    ) -> CapabilityExecution:
        """Return a capability execution or raise an error."""

        execution = (
            await capability_execution_repository
            .get_by_id(
                session,
                execution_id,
            )
        )

        if execution is None:
            raise CapabilityExecutionNotFoundError(
                "Capability execution was not found."
            )

        return execution

    async def confirm(
        self,
        session: AsyncSession,
        execution_id: UUID,
    ) -> CapabilityExecution:
        """Record customer confirmation."""

        execution = await self.get(
            session,
            execution_id,
        )

        if execution.status == "ready":
            return execution

        if (
            execution.status
            != "awaiting_customer_confirmation"
        ):
            raise CapabilityExecutionConflictError(
                "This execution is not awaiting "
                "customer confirmation."
            )

        execution.confirmed_at = (
            datetime.now(UTC)
        )

        execution.status = "ready"

        await session.commit()
        await session.refresh(
            execution
        )

        return execution

    async def approve(
        self,
        session: AsyncSession,
        execution_id: UUID,
    ) -> CapabilityExecution:
        """Record organization-owner approval."""

        execution = await self.get(
            session,
            execution_id,
        )

        if execution.status == "ready":
            return execution

        if (
            execution.status
            != "awaiting_owner_approval"
        ):
            raise CapabilityExecutionConflictError(
                "This execution is not awaiting "
                "owner approval."
            )

        execution.approved_at = (
            datetime.now(UTC)
        )

        execution.status = "ready"

        await session.commit()
        await session.refresh(
            execution
        )

        return execution

    async def cancel(
        self,
        session: AsyncSession,
        execution_id: UUID,
        payload: CapabilityExecutionCancel,
    ) -> CapabilityExecution:
        """Cancel a non-terminal execution."""

        execution = await self.get(
            session,
            execution_id,
        )

        terminal_statuses = {
            "succeeded",
            "failed",
            "cancelled",
        }

        if execution.status in terminal_statuses:
            raise CapabilityExecutionConflictError(
                "A completed execution cannot be cancelled."
            )

        if execution.status == "executing":
            raise CapabilityExecutionConflictError(
                "An executing capability cannot be cancelled."
            )

        execution.status = "cancelled"

        execution.error_message = (
            payload.reason
        )

        execution.completed_at = (
            datetime.now(UTC)
        )

        await session.commit()
        await session.refresh(
            execution
        )

        return execution

    async def execute(
        self,
        session: AsyncSession,
        execution_id: UUID,
    ) -> CapabilityExecution:
        """Execute a capability through its selected connector."""

        execution = await self.get(
            session,
            execution_id,
        )

        if execution.status == "succeeded":
            return execution

        if execution.status != "ready":
            raise CapabilityExecutionConflictError(
                "Only ready executions can be executed."
            )

        connection = (
            await connected_system_repository.get_by_id(
                session,
                execution.connected_system_id,
            )
        )

        if connection is None:
            raise CapabilityExecutionConnectionNotFoundError(
                "Connected system was not found."
            )

        capability = (
            await capability_definition_repository.get_by_id(
                session,
                execution.capability_definition_id,
            )
        )

        if capability is None:
            raise CapabilityExecutionCapabilityNotFoundError(
                "Capability definition was not found."
            )

        access_result = (
            await capability_access_service.evaluate(
                session,
                CapabilityAccessRequest(
                    connection_id=(
                        connection.id
                    ),
                    capability_key=(
                        capability.key
                    ),
                    context=(
                        execution.input_payload
                    ),
                ),
            )
        )

        if access_result.decision == "blocked":
            execution.status = "blocked"

            execution.access_decision = (
                access_result.decision
            )

            execution.execution_mode = (
                access_result.execution_mode
            )

            execution.access_reason = (
                access_result.reason
            )

            await session.commit()
            await session.refresh(
                execution
            )

            return execution

        if (
            access_result.decision
            == "customer_confirmation_required"
            and execution.confirmed_at is None
        ):
            execution.status = (
                "awaiting_customer_confirmation"
            )

            await session.commit()
            await session.refresh(
                execution
            )

            return execution

        if (
            access_result.decision
            == "owner_approval_required"
            and execution.approved_at is None
        ):
            execution.status = (
                "awaiting_owner_approval"
            )

            await session.commit()
            await session.refresh(
                execution
            )

            return execution

        connector_definition = (
            await connector_definition_repository.get_by_id(
                session,
                connection.connector_definition_id,
            )
        )

        if connector_definition is None:
            raise CapabilityExecutionValidationError(
                "Connector definition was not found."
            )

        connector_adapter = (
            connector_adapter_registry.get(
                connector_definition.key
            )
        )

        if connector_adapter is None:
            raise CapabilityExecutionValidationError(
                "No connector adapter is registered for "
                f"'{connector_definition.key}'."
            )

        connector_mapping = (
            await connector_capability_repository
            .get_by_connector_and_capability(
                session,
                connector_definition_id=(
                    connection.connector_definition_id
                ),
                capability_definition_id=(
                    capability.id
                ),
            )
        )

        if (
            connector_mapping is None
            or not connector_mapping.is_active
        ):
            raise CapabilityExecutionValidationError(
                "The connector capability mapping is unavailable."
            )

        handler = (
            capability_handler_registry.get(
                connector_mapping.implementation_key
            )
        )

        if handler is None:
            raise CapabilityExecutionValidationError(
                "No universal capability handler is "
                "registered for "
                f"'{connector_mapping.implementation_key}'."
            )

        policy = (
            await connection_capability_policy_repository
            .get_by_connection_and_capability(
                session,
                connected_system_id=(
                    connection.id
                ),
                capability_definition_id=(
                    capability.id
                ),
            )
        )

        if policy is None:
            raise CapabilityExecutionValidationError(
                "Capability policy was not found."
            )

        try:
            credentials = (
                await connection_credential_service
                .get_decrypted_credentials(
                    session,
                    connection_id=(
                        connection.id
                    ),
                )
            )

        except ConnectionCredentialNotFoundError as exc:
            raise CapabilityExecutionValidationError(
                "Connection credentials were not found."
            ) from exc

        except ConnectionCredentialUnavailableError as exc:
            raise CapabilityExecutionValidationError(
                str(exc)
            ) from exc

        execution.status = "executing"

        execution.started_at = (
            datetime.now(UTC)
        )

        execution.error_message = None

        await session.commit()
        await session.refresh(
            execution
        )

        handler_input_payload = dict(
            execution.input_payload
        )

        handler_input_payload[
            "idempotency_key"
        ] = (
            execution.idempotency_key
            or (
                "capability-execution:"
                f"{execution.id}"
            )
        )

        try:
            result = await handler.execute(
                connector_adapter=(
                    connector_adapter
                ),
                connection=connection,
                credentials=credentials,
                input_payload=(
                    handler_input_payload
                ),
                policy_settings=(
                    policy.settings
                ),
                connector_configuration=(
                    connector_mapping
                    .configuration_schema
                ),
            )

        except CapabilityHandlerError as exc:
            execution.status = "failed"

            execution.error_message = (
                str(exc)
            )

            execution.completed_at = (
                datetime.now(UTC)
            )

            await session.commit()
            await session.refresh(
                execution
            )

            return execution

        execution.status = "succeeded"

        execution.output_payload = {
            "message": result.message,
            **result.output_payload,
        }

        execution.error_message = None

        execution.completed_at = (
            datetime.now(UTC)
        )

        await session.commit()
        await session.refresh(
            execution
        )

        return execution


capability_execution_service = (
    CapabilityExecutionService()
)