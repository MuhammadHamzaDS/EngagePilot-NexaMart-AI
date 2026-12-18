from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.connection_credential import ConnectionCredential


class ConnectionCredentialRepository:
    """Provide database operations for encrypted credentials."""

    async def create(
        self,
        session: AsyncSession,
        *,
        connected_system_id: UUID,
        credential_type: str,
        encrypted_payload: str,
        credential_keys: list[str],
        expires_at,
    ) -> ConnectionCredential:
        """Create encrypted connection credentials."""

        credential = ConnectionCredential(
            connected_system_id=connected_system_id,
            credential_type=credential_type,
            encrypted_payload=encrypted_payload,
            credential_keys=credential_keys,
            expires_at=expires_at,
        )

        session.add(credential)

        await session.flush()
        await session.refresh(credential)

        return credential

    async def get_by_connection_id(
        self,
        session: AsyncSession,
        connected_system_id: UUID,
    ) -> ConnectionCredential | None:
        """Return credentials belonging to a connected system."""

        statement = select(ConnectionCredential).where(
            ConnectionCredential.connected_system_id
            == connected_system_id
        )

        result = await session.execute(statement)

        return result.scalar_one_or_none()


    async def get_by_connection_id_for_update(
        self,
        session: AsyncSession,
        connected_system_id: UUID,
    ) -> ConnectionCredential | None:
        """Lock and return credentials for safe token rotation."""

        statement = (
            select(ConnectionCredential)
            .where(
                ConnectionCredential.connected_system_id
                == connected_system_id
            )
            .with_for_update()
        )

        result = await session.execute(statement)

        return result.scalar_one_or_none()


connection_credential_repository = (
    ConnectionCredentialRepository()
)

