from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.connectors import (
    connector_adapter_registry,
)
from app.connectors.exceptions import (
    ConnectorAdapterError,
)
from app.repositories.connected_system import (
    connected_system_repository,
)
from app.repositories.connector_definition import (
    connector_definition_repository,
)
from app.schemas.connection_verification import (
    ConnectionVerificationResponse,
)
from app.services.connection_credential import (
    ConnectionCredentialNotFoundError,
    ConnectionCredentialUnavailableError,
    connection_credential_service,
)


class ConnectionNotFoundForVerificationError(Exception):
    """Raised when a connected system does not exist."""


class ConnectorNotFoundForVerificationError(Exception):
    """Raised when the connector definition does not exist."""


class ConnectionVerificationValidationError(Exception):
    """Raised when a connection cannot be verified."""


class ConnectionVerificationService:
    """Verify connected systems through registered adapters."""

    async def verify(
        self,
        session: AsyncSession,
        *,
        connection_id: UUID,
    ) -> ConnectionVerificationResponse:
        """Verify credentials and remote-system connectivity."""

        connection = (
            await connected_system_repository.get_by_id(
                session,
                connection_id,
            )
        )

        if connection is None:
            raise ConnectionNotFoundForVerificationError(
                "Connected system was not found."
            )

        if not connection.is_active:
            raise ConnectionVerificationValidationError(
                "A disabled connected system cannot be verified."
            )

        connector = (
            await connector_definition_repository.get_by_id(
                session,
                connection.connector_definition_id,
            )
        )

        if connector is None:
            raise ConnectorNotFoundForVerificationError(
                "Connector definition was not found."
            )

        if not connector.is_active:
            raise ConnectionVerificationValidationError(
                "The connector definition is inactive."
            )

        adapter = connector_adapter_registry.get(
            connector.key
        )

        if adapter is None:
            raise ConnectionVerificationValidationError(
                "No adapter is registered for this connector."
            )

        try:
            credentials = (
                await connection_credential_service
                .get_decrypted_credentials(
                    session,
                    connection_id=connection_id,
                )
            )

        except ConnectionCredentialNotFoundError as exc:
            raise ConnectionVerificationValidationError(
                "Save connection credentials before verification."
            ) from exc

        except ConnectionCredentialUnavailableError as exc:
            raise ConnectionVerificationValidationError(
                str(exc)
            ) from exc

        verification_time = datetime.now(UTC)

        try:
            result = await adapter.verify(
                connection=connection,
                credentials=credentials,
            )

        except ConnectorAdapterError as exc:
            connection.status = "error"

            await session.commit()

            return ConnectionVerificationResponse(
                connection_id=connection.id,
                connector_definition_id=connector.id,
                connector_key=connector.key,
                verification_status="failed",
                connection_status="error",
                external_identifier=(
                    connection.external_identifier
                ),
                display_name=connection.name,
                message=str(exc),
                metadata={},
                verified_at=verification_time,
            )

        connection.status = "connected"

        if result.external_identifier is not None:
            connection.external_identifier = (
                result.external_identifier
            )

        await session.commit()
        await session.refresh(connection)

        return ConnectionVerificationResponse(
            connection_id=connection.id,
            connector_definition_id=connector.id,
            connector_key=connector.key,
            verification_status="verified",
            connection_status="connected",
            external_identifier=(
                connection.external_identifier
            ),
            display_name=result.display_name,
            message=result.message,
            metadata=result.metadata,
            verified_at=verification_time,
        )


connection_verification_service = (
    ConnectionVerificationService()
)