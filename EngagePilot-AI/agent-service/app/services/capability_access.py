from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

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
from app.repositories.connector_definition import (
    connector_definition_repository,
)
from app.schemas.capability_access import (
    CapabilityAccessRequest,
    CapabilityAccessResponse,
)


class ConnectionNotFoundForAccessError(Exception):
    """Raised when the connected system does not exist."""


class CapabilityNotFoundForAccessError(Exception):
    """Raised when the capability definition does not exist."""


class CapabilityAccessService:
    """Evaluate whether an agent capability may be executed."""

    @staticmethod
    def build_response(
        *,
        connection_id: UUID,
        connector_definition_id: UUID,
        capability_definition_id: UUID,
        capability_key: str,
        action_type: str,
        risk_level: str,
        supported_by_connector: bool,
        policy_configured: bool,
        is_enabled: bool,
        execution_mode: str,
        decision: str,
        allowed_now: bool,
        reason: str,
    ) -> CapabilityAccessResponse:
        """Build a consistent capability access response."""

        return CapabilityAccessResponse(
            connection_id=connection_id,
            connector_definition_id=connector_definition_id,
            capability_definition_id=capability_definition_id,
            capability_key=capability_key,
            action_type=action_type,
            risk_level=risk_level,
            supported_by_connector=supported_by_connector,
            policy_configured=policy_configured,
            is_enabled=is_enabled,
            execution_mode=execution_mode,
            decision=decision,
            allowed_now=allowed_now,
            reason=reason,
        )

    async def evaluate(
        self,
        session: AsyncSession,
        payload: CapabilityAccessRequest,
    ) -> CapabilityAccessResponse:
        """Evaluate connector support and owner permissions."""

        connection = await connected_system_repository.get_by_id(
            session,
            payload.connection_id,
        )

        if connection is None:
            raise ConnectionNotFoundForAccessError(
                "Connected system was not found."
            )

        capability = (
            await capability_definition_repository.get_by_key(
                session,
                payload.capability_key,
            )
        )

        if capability is None:
            raise CapabilityNotFoundForAccessError(
                "Capability definition was not found."
            )

        connector = (
            await connector_definition_repository.get_by_id(
                session,
                connection.connector_definition_id,
            )
        )

        connector_mapping = (
            await connector_capability_repository
            .get_by_connector_and_capability(
                session,
                connector_definition_id=(
                    connection.connector_definition_id
                ),
                capability_definition_id=capability.id,
            )
        )

        supported_by_connector = (
            connector_mapping is not None
            and connector_mapping.is_active
        )

        policy = (
            await connection_capability_policy_repository
            .get_by_connection_and_capability(
                session,
                connected_system_id=connection.id,
                capability_definition_id=capability.id,
            )
        )

        policy_configured = policy is not None

        is_enabled = (
            policy.is_enabled
            if policy is not None
            else False
        )

        execution_mode = (
            policy.execution_mode
            if policy is not None
            else "disabled"
        )

        response_arguments = {
            "connection_id": connection.id,
            "connector_definition_id": (
                connection.connector_definition_id
            ),
            "capability_definition_id": capability.id,
            "capability_key": capability.key,
            "action_type": capability.action_type,
            "risk_level": capability.risk_level,
            "supported_by_connector": supported_by_connector,
            "policy_configured": policy_configured,
            "is_enabled": is_enabled,
            "execution_mode": execution_mode,
        }

        if connector is None or not connector.is_active:
            return self.build_response(
                **response_arguments,
                decision="blocked",
                allowed_now=False,
                reason=(
                    "The connector definition is unavailable "
                    "or inactive."
                ),
            )

        if not connection.is_active:
            return self.build_response(
                **response_arguments,
                decision="blocked",
                allowed_now=False,
                reason="The connected system is disabled.",
            )

        if connection.status != "connected":
            return self.build_response(
                **response_arguments,
                decision="blocked",
                allowed_now=False,
                reason=(
                    "The connected system is not ready. "
                    f"Current status: {connection.status}."
                ),
            )

        if not capability.is_active:
            return self.build_response(
                **response_arguments,
                decision="blocked",
                allowed_now=False,
                reason="The capability definition is inactive.",
            )

        if not supported_by_connector:
            return self.build_response(
                **response_arguments,
                decision="blocked",
                allowed_now=False,
                reason=(
                    "The connector does not support this capability."
                ),
            )

        if not policy_configured:
            return self.build_response(
                **response_arguments,
                decision="blocked",
                allowed_now=False,
                reason=(
                    "No capability policy is configured "
                    "for this connected system."
                ),
            )

        if not is_enabled:
            return self.build_response(
                **response_arguments,
                decision="blocked",
                allowed_now=False,
                reason=(
                    "The capability is disabled by the organization."
                ),
            )

        if execution_mode == "disabled":
            return self.build_response(
                **response_arguments,
                decision="blocked",
                allowed_now=False,
                reason=(
                    "The capability execution mode is disabled."
                ),
            )

        if (
            capability.risk_level == "critical"
            and execution_mode != "owner_approval"
        ):
            return self.build_response(
                **response_arguments,
                decision="blocked",
                allowed_now=False,
                reason=(
                    "Critical-risk capabilities require "
                    "owner approval."
                ),
            )

        if (
            capability.action_type == "write"
            and capability.risk_level == "high"
            and execution_mode == "direct"
        ):
            return self.build_response(
                **response_arguments,
                decision="blocked",
                allowed_now=False,
                reason=(
                    "High-risk write capabilities cannot "
                    "execute directly."
                ),
            )

        if execution_mode == "direct":
            return self.build_response(
                **response_arguments,
                decision="execute_directly",
                allowed_now=True,
                reason=(
                    "The capability is enabled for direct execution."
                ),
            )

        if execution_mode == "customer_confirmation":
            return self.build_response(
                **response_arguments,
                decision="customer_confirmation_required",
                allowed_now=False,
                reason=(
                    "Verified customer confirmation is required "
                    "before execution."
                ),
            )

        if execution_mode == "owner_approval":
            return self.build_response(
                **response_arguments,
                decision="owner_approval_required",
                allowed_now=False,
                reason=(
                    "Organization owner approval is required "
                    "before execution."
                ),
            )

        return self.build_response(
            **response_arguments,
            decision="blocked",
            allowed_now=False,
            reason="The capability execution mode is invalid.",
        )


capability_access_service = CapabilityAccessService()