import logging
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.connectors.shopify_oauth import (
    ShopifyOAuthError,
    ShopifyTokenBundle,
    shopify_oauth_client,
)
from app.core.config import settings
from app.core.security import (
    CredentialEncryptionError,
    credential_encryption_service,
)
from app.db.session import AsyncSessionFactory
from app.models.connection_credential import ConnectionCredential
from app.repositories.connected_system import (
    connected_system_repository,
)
from app.repositories.connection_credential import (
    connection_credential_repository,
)
from app.repositories.connector_definition import (
    connector_definition_repository,
)
from app.schemas.connection_credential import (
    ConnectionCredentialUpsert,
)


logger = logging.getLogger(__name__)


class ConnectionNotFoundForCredentialError(Exception):
    """Raised when the connected system does not exist."""


class ConnectionCredentialNotFoundError(Exception):
    """Raised when connection credentials do not exist."""


class ConnectionCredentialValidationError(Exception):
    """Raised when credential data is invalid."""


class ConnectionCredentialConflictError(Exception):
    """Raised when credentials could not be saved."""


class ConnectionCredentialUnavailableError(Exception):
    """Raised when credentials cannot be used internally."""


class ConnectionCredentialService:
    """Store, retrieve and safely rotate encrypted credentials."""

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
            raise ConnectionNotFoundForCredentialError(
                "Connected system was not found."
            )

        return connection

    async def upsert(
        self,
        session: AsyncSession,
        *,
        connection_id: UUID,
        payload: ConnectionCredentialUpsert,
    ) -> ConnectionCredential:
        """Create or replace encrypted credentials."""

        connection = await self.get_connection(
            session,
            connection_id,
        )

        if not connection.is_active:
            raise ConnectionCredentialValidationError(
                "Credentials cannot be saved for a disabled connection."
            )

        try:
            encrypted_payload = (
                credential_encryption_service.encrypt_payload(
                    payload.credentials
                )
            )
        except CredentialEncryptionError as exc:
            raise ConnectionCredentialValidationError(
                str(exc)
            ) from exc

        credential_keys = sorted(
            payload.credentials.keys()
        )

        credential = (
            await connection_credential_repository
            .get_by_connection_id(
                session,
                connection_id,
            )
        )

        try:
            if credential is None:
                credential = (
                    await connection_credential_repository.create(
                        session,
                        connected_system_id=connection_id,
                        credential_type=payload.credential_type,
                        encrypted_payload=encrypted_payload,
                        credential_keys=credential_keys,
                        expires_at=payload.expires_at,
                    )
                )
            else:
                credential.credential_type = (
                    payload.credential_type
                )
                credential.encrypted_payload = encrypted_payload
                credential.credential_keys = credential_keys
                credential.expires_at = payload.expires_at
                credential.last_rotated_at = datetime.now(UTC)
                credential.is_active = True

            connection.status = "pending"

            await session.commit()
            await session.refresh(credential)

            return credential

        except IntegrityError as exc:
            await session.rollback()

            raise ConnectionCredentialConflictError(
                "Connection credentials could not be saved."
            ) from exc

    async def get_metadata(
        self,
        session: AsyncSession,
        *,
        connection_id: UUID,
    ) -> ConnectionCredential:
        """Return non-sensitive credential metadata."""

        await self.get_connection(
            session,
            connection_id,
        )

        credential = (
            await connection_credential_repository
            .get_by_connection_id(
                session,
                connection_id,
            )
        )

        if credential is None:
            raise ConnectionCredentialNotFoundError(
                "Connection credentials were not found."
            )

        return credential

    async def get_decrypted_credentials(
        self,
        session: AsyncSession,
        *,
        connection_id: UUID,
    ) -> dict[str, str]:
        """Return usable credentials and rotate Shopify tokens when needed."""

        connection = await self.get_connection(
            session,
            connection_id,
        )

        credential = await self.get_metadata(
            session,
            connection_id=connection_id,
        )

        if not credential.is_active:
            raise ConnectionCredentialUnavailableError(
                "Connection credentials are disabled."
            )

        try:
            credentials = (
                credential_encryption_service.decrypt_payload(
                    credential.encrypted_payload
                )
            )
        except CredentialEncryptionError as exc:
            raise ConnectionCredentialUnavailableError(
                str(exc)
            ) from exc

        current_time = datetime.now(UTC)
        refresh_leeway = timedelta(
            seconds=max(
                0,
                settings.shopify_token_refresh_leeway_seconds,
            )
        )

        if (
            credential.expires_at is None
            or credential.expires_at
            > current_time + refresh_leeway
        ):
            return credentials

        connector = (
            await connector_definition_repository.get_by_id(
                session,
                connection.connector_definition_id,
            )
        )

        is_refreshable_shopify = (
            connector is not None
            and connector.key == "shopify"
            and credential.credential_type == "oauth2"
        )

        if not is_refreshable_shopify:
            if credential.expires_at <= current_time:
                raise ConnectionCredentialUnavailableError(
                    "Connection credentials have expired."
                )

            return credentials

        return await self._refresh_shopify_credentials(
            connection_id=connection_id,
        )

    async def _refresh_shopify_credentials(
        self,
        *,
        connection_id: UUID,
    ) -> dict[str, str]:
        """Rotate Shopify tokens in an isolated locked transaction."""

        async with AsyncSessionFactory() as refresh_session:
            connection = (
                await connected_system_repository.get_by_id(
                    refresh_session,
                    connection_id,
                )
            )

            if connection is None:
                raise ConnectionNotFoundForCredentialError(
                    "Connected system was not found."
                )

            credential = (
                await connection_credential_repository
                .get_by_connection_id_for_update(
                    refresh_session,
                    connection_id,
                )
            )

            if credential is None:
                raise ConnectionCredentialNotFoundError(
                    "Connection credentials were not found."
                )

            if not credential.is_active:
                await refresh_session.rollback()

                raise ConnectionCredentialUnavailableError(
                    "Connection credentials are disabled."
                )

            try:
                credentials = (
                    credential_encryption_service
                    .decrypt_payload(
                        credential.encrypted_payload
                    )
                )
            except CredentialEncryptionError as exc:
                await refresh_session.rollback()

                raise ConnectionCredentialUnavailableError(
                    str(exc)
                ) from exc

            current_time = datetime.now(UTC)
            refresh_leeway = timedelta(
                seconds=max(
                    0,
                    settings.shopify_token_refresh_leeway_seconds,
                )
            )

            if (
                credential.expires_at is None
                or credential.expires_at
                > current_time + refresh_leeway
            ):
                await refresh_session.rollback()
                return credentials

            old_token_still_valid = (
                credential.expires_at > current_time
            )

            try:
                refreshed_bundle = (
                    await self._request_shopify_refresh(
                        credentials=credentials,
                        current_time=current_time,
                    )
                )

                refreshed_credentials = (
                    self._merge_shopify_token_bundle(
                        existing_credentials=credentials,
                        token_bundle=refreshed_bundle,
                    )
                )

                encrypted_payload = (
                    credential_encryption_service
                    .encrypt_payload(
                        refreshed_credentials
                    )
                )

                credential.encrypted_payload = encrypted_payload
                credential.credential_keys = sorted(
                    refreshed_credentials.keys()
                )
                credential.expires_at = (
                    refreshed_bundle.access_expires_at
                )
                credential.last_rotated_at = current_time
                credential.is_active = True

                connection.status = "connected"

                await refresh_session.commit()

                return refreshed_credentials

            except (
                ShopifyOAuthError,
                CredentialEncryptionError,
                ConnectionCredentialUnavailableError,
            ) as exc:
                await refresh_session.rollback()

                if old_token_still_valid:
                    logger.warning(
                        "Shopify token refresh failed before expiry; "
                        "continuing with the current access token.",
                        exc_info=True,
                    )
                    return credentials

                connection = (
                    await connected_system_repository.get_by_id(
                        refresh_session,
                        connection_id,
                    )
                )

                if connection is not None:
                    connection.status = "error"
                    await refresh_session.commit()

                raise ConnectionCredentialUnavailableError(
                    str(exc)
                ) from exc

    async def _request_shopify_refresh(
        self,
        *,
        credentials: dict[str, str],
        current_time: datetime,
    ) -> ShopifyTokenBundle:
        """Validate refresh metadata and call Shopify token rotation."""

        shop_domain = credentials.get(
            "shop_domain",
            "",
        ).strip()

        refresh_token = credentials.get(
            "refresh_token",
            "",
        ).strip()

        if not shop_domain or not refresh_token:
            raise ConnectionCredentialUnavailableError(
                "Shopify refresh credentials are missing."
            )

        refresh_expires_at = self._parse_optional_datetime(
            credentials.get("refresh_token_expires_at")
        )

        if (
            refresh_expires_at is not None
            and refresh_expires_at <= current_time
        ):
            raise ConnectionCredentialUnavailableError(
                "Shopify refresh token has expired. "
                "Reconnect the store."
            )

        return await shopify_oauth_client.refresh_access_token(
            shop_domain=(
                shopify_oauth_client.normalize_shop_domain(
                    shop_domain
                )
            ),
            refresh_token=refresh_token,
        )

    @staticmethod
    def _merge_shopify_token_bundle(
        *,
        existing_credentials: dict[str, str],
        token_bundle: ShopifyTokenBundle,
    ) -> dict[str, str]:
        """Replace rotating token fields while preserving store access."""

        merged_credentials = {
            **existing_credentials,
            "access_token": token_bundle.access_token,
            "scope": ",".join(sorted(token_bundle.scopes)),
            "token_mode": (
                "expiring_offline"
                if token_bundle.access_expires_at is not None
                else "non_expiring_offline"
            ),
        }

        if token_bundle.refresh_token is not None:
            merged_credentials["refresh_token"] = (
                token_bundle.refresh_token
            )

        if token_bundle.access_expires_at is not None:
            merged_credentials["access_token_expires_at"] = (
                token_bundle.access_expires_at.isoformat()
            )
        else:
            merged_credentials.pop(
                "access_token_expires_at",
                None,
            )

        if token_bundle.refresh_expires_at is not None:
            merged_credentials["refresh_token_expires_at"] = (
                token_bundle.refresh_expires_at.isoformat()
            )
        else:
            merged_credentials.pop(
                "refresh_token_expires_at",
                None,
            )

        return merged_credentials

    @staticmethod
    def _parse_optional_datetime(
        value: str | None,
    ) -> datetime | None:
        """Parse an encrypted ISO timestamp as an aware UTC value."""

        if not value:
            return None

        try:
            parsed_value = datetime.fromisoformat(value)
        except ValueError as exc:
            raise ConnectionCredentialUnavailableError(
                "Stored Shopify token metadata is invalid."
            ) from exc

        if parsed_value.tzinfo is None:
            parsed_value = parsed_value.replace(
                tzinfo=UTC
            )

        return parsed_value.astimezone(UTC)

    async def disable(
        self,
        session: AsyncSession,
        *,
        connection_id: UUID,
    ) -> None:
        """Disable credentials without exposing or deleting them."""

        credential = await self.get_metadata(
            session,
            connection_id=connection_id,
        )

        credential.is_active = False

        connection = await self.get_connection(
            session,
            connection_id,
        )

        connection.status = "pending"

        await session.commit()


connection_credential_service = ConnectionCredentialService()
