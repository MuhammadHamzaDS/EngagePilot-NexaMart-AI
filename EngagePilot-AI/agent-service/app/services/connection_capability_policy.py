from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.connection_capability_policy import (
    ConnectionCapabilityPolicy,
)
from app.repositories.capability_definition import (
    capability_definition_repository,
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
from app.schemas.connection_capability_policy import (
    ConnectionCapabilityPolicyListResponse,
    ConnectionCapabilityPolicyRead,
    ConnectionCapabilityPolicyUpdate,
    ConnectionCapabilitySyncResponse,
)


class ConnectionNotFoundForPolicyError(Exception):
    """Raised when the connected system does not exist."""


class CapabilityNotSupportedByConnectionError(Exception):
    """Raised when the connection's connector does not support a capability."""


class ConnectionCapabilityPolicyValidationError(Exception):
    """Raised when a capability policy configuration is invalid."""


class ConnectionCapabilityPolicyConflictError(Exception):
    """Raised when a conflicting policy already exists."""


class ConnectionCapabilityPolicyService:
    """Handle connection capability permission rules."""

    async def get_connection(
        self,
        session: AsyncSession,
        connection_id: UUID,
    ):
        """Return a connected system or raise an error."""

        connection = await connected_system_repository.get_by_id(
            session,
            connection_id,
        )

        if connection is None:
            raise ConnectionNotFoundForPolicyError(
                "Connected system was not found."
            )

        return connection

    async def synchronize(
        self,
        session: AsyncSession,
        *,
        connection_id: UUID,
    ) -> ConnectionCapabilitySyncResponse:
        """Create safe default policies for supported capabilities."""

        connection = await self.get_connection(
            session,
            connection_id,
        )

        connector_capabilities = (
            await connector_capability_repository.list_by_connector(
                session,
                connector_definition_id=(
                    connection.connector_definition_id
                ),
                limit=1000,
                offset=0,
                active_only=True,
                module_key=None,
                search=None,
            )
        )

        supported_capabilities = [
            mapping
            for mapping in connector_capabilities
            if mapping.capability_definition.is_active
        ]

        existing_capability_ids = (
            await connection_capability_policy_repository
            .existing_capability_ids(
                session,
                connected_system_id=connection_id,
            )
        )

        created_policies = 0

        try:
            for mapping in supported_capabilities:
                capability_id = (
                    mapping.capability_definition_id
                )

                if capability_id in existing_capability_ids:
                    continue

                await connection_capability_policy_repository.create(
                    session,
                    connected_system_id=connection_id,
                    capability_definition_id=capability_id,
                    is_enabled=False,
                    execution_mode="disabled",
                    settings={},
                )

                created_policies += 1

            await session.commit()

        except IntegrityError as exc:
            await session.rollback()

            raise ConnectionCapabilityPolicyConflictError(
                "Capability policies could not be synchronized."
            ) from exc

        return ConnectionCapabilitySyncResponse(
            connection_id=connection_id,
            total_supported_capabilities=len(
                supported_capabilities
            ),
            created_policies=created_policies,
        )

    async def list_for_connection(
        self,
        session: AsyncSession,
        *,
        connection_id: UUID,
        limit: int,
        offset: int,
        enabled_only: bool,
        module_key: str | None,
    ) -> ConnectionCapabilityPolicyListResponse:
        """Return capability policies for a connected system."""

        await self.get_connection(
            session,
            connection_id,
        )

        normalized_module_key = (
            module_key.strip().lower()
            if module_key is not None
            else None
        )

        policies = (
            await connection_capability_policy_repository
            .list_by_connection(
                session,
                connected_system_id=connection_id,
                limit=limit,
                offset=offset,
                enabled_only=enabled_only,
                module_key=normalized_module_key,
            )
        )

        total = (
            await connection_capability_policy_repository
            .count_by_connection(
                session,
                connected_system_id=connection_id,
                enabled_only=enabled_only,
                module_key=normalized_module_key,
            )
        )

        return ConnectionCapabilityPolicyListResponse(
            items=[
                ConnectionCapabilityPolicyRead.model_validate(
                    policy
                )
                for policy in policies
            ],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def update(
        self,
        session: AsyncSession,
        *,
        connection_id: UUID,
        capability_id: UUID,
        payload: ConnectionCapabilityPolicyUpdate,
    ) -> ConnectionCapabilityPolicy:
        """Update one connection capability policy."""

        connection = await self.get_connection(
            session,
            connection_id,
        )

        connector_mapping = (
            await connector_capability_repository
            .get_by_connector_and_capability(
                session,
                connector_definition_id=(
                    connection.connector_definition_id
                ),
                capability_definition_id=capability_id,
            )
        )

        if (
            connector_mapping is None
            or not connector_mapping.is_active
        ):
            raise CapabilityNotSupportedByConnectionError(
                "This connection does not support the requested capability."
            )

        capability = (
            await capability_definition_repository.get_by_id(
                session,
                capability_id,
            )
        )

        if capability is None or not capability.is_active:
            raise CapabilityNotSupportedByConnectionError(
                "The requested capability is unavailable."
            )

        policy = (
            await connection_capability_policy_repository
            .get_by_connection_and_capability(
                session,
                connected_system_id=connection_id,
                capability_definition_id=capability_id,
            )
        )

        if policy is None:
            policy = (
                await connection_capability_policy_repository.create(
                    session,
                    connected_system_id=connection_id,
                    capability_definition_id=capability_id,
                    is_enabled=False,
                    execution_mode="disabled",
                    settings={},
                )
            )

        update_data = payload.model_dump(
            exclude_unset=True,
        )

        target_enabled = update_data.get(
            "is_enabled",
            policy.is_enabled,
        )

        target_execution_mode = update_data.get(
            "execution_mode",
            policy.execution_mode,
        )

        if (
            "execution_mode" in update_data
            and target_execution_mode != "disabled"
            and "is_enabled" not in update_data
        ):
            target_enabled = True

        if target_execution_mode == "disabled":
            target_enabled = False

        if target_enabled and target_execution_mode == "disabled":
            default_mode = capability.default_execution_mode

            if default_mode == "disabled":
                raise ConnectionCapabilityPolicyValidationError(
                    "An execution mode is required when enabling "
                    "this capability."
                )

            target_execution_mode = default_mode

        if (
            capability.risk_level == "critical"
            and target_enabled
            and target_execution_mode != "owner_approval"
        ):
            raise ConnectionCapabilityPolicyValidationError(
                "Critical-risk capabilities require owner approval."
            )

        if (
            capability.action_type == "write"
            and capability.risk_level == "high"
            and target_enabled
            and target_execution_mode == "direct"
        ):
            raise ConnectionCapabilityPolicyValidationError(
                "High-risk write capabilities cannot use direct execution."
            )

        policy.is_enabled = target_enabled
        policy.execution_mode = target_execution_mode

        if "settings" in update_data:
            policy.settings = update_data["settings"] or {}

        try:
            await session.commit()

            updated_policy = (
                await connection_capability_policy_repository
                .get_by_connection_and_capability(
                    session,
                    connected_system_id=connection_id,
                    capability_definition_id=capability_id,
                )
            )

            if updated_policy is None:
                raise ConnectionCapabilityPolicyConflictError(
                    "Updated policy could not be loaded."
                )

            return updated_policy

        except IntegrityError as exc:
            await session.rollback()

            raise ConnectionCapabilityPolicyConflictError(
                "Capability policy update could not be completed."
            ) from exc


connection_capability_policy_service = (
    ConnectionCapabilityPolicyService()
)