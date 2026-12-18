from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from secrets import token_urlsafe
from urllib.parse import urlencode, urlparse, urlunparse
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.connectors.shopify_oauth import (
    ShopifyOAuthError,
    ShopifyOAuthRemoteError,
    ShopifyOAuthValidationError,
    ShopifyShopIdentity,
    ShopifyTokenBundle,
    shopify_oauth_client,
)
from app.core.config import settings
from app.core.security import (
    CredentialEncryptionError,
    credential_encryption_service,
)
from app.models.connected_system import ConnectedSystem
from app.models.connection_credential import ConnectionCredential
from app.models.shopify_oauth_session import ShopifyOAuthSession
from app.models.user import User
from app.repositories.connected_system import (
    connected_system_repository,
)
from app.repositories.connection_credential import (
    connection_credential_repository,
)
from app.repositories.connector_definition import (
    connector_definition_repository,
)
from app.repositories.organization import (
    organization_repository,
)
from app.repositories.shopify_oauth_session import (
    shopify_oauth_session_repository,
)
from app.repositories.user import user_repository
from app.schemas.shopify_oauth import (
    ShopifyOAuthAuthorizeRequest,
    ShopifyOAuthAuthorizeResponse,
    ShopifyOAuthCallbackResult,
)
from app.services.connection_capability_policy import (
    ConnectionCapabilityPolicyConflictError,
    ConnectionNotFoundForPolicyError,
    connection_capability_policy_service,
)
from app.services.organization_membership import (
    MembershipPermissionError,
    organization_membership_service,
)


logger = logging.getLogger(__name__)


class ShopifyOAuthPermissionError(Exception):
    """Raised when a user cannot connect Shopify for an organization."""


class ShopifyOAuthConflictError(Exception):
    """Raised when a Shopify shop is already owned by another organization."""


class ShopifyOAuthProcessingError(Exception):
    """Raised when Shopify authorization cannot be completed."""


@dataclass(frozen=True, slots=True)
class ShopifyOAuthStartResult:
    """Response and browser state generated for authorization."""

    response: ShopifyOAuthAuthorizeResponse
    signed_state_cookie: str


@dataclass(frozen=True, slots=True)
class ShopifyOAuthLaunchResult:
    """First-party browser launch information for Shopify OAuth."""

    authorization_url: str
    signed_state_cookie: str



class ShopifyOAuthService:
    """Securely authorize and persist Shopify installations."""

    @staticmethod
    def _state_hash(raw_state: str) -> str:
        """Return the database-safe OAuth state hash."""

        return sha256(
            raw_state.encode("utf-8")
        ).hexdigest()


    @staticmethod
    def _build_launch_url(
        *,
        state: str,
        shop_domain: str,
    ) -> str:
        """Build a public first-party bridge URL for the browser."""

        redirect_uri = shopify_oauth_client.get_redirect_uri()
        parsed_redirect = urlparse(redirect_uri)
        launch_path = (
            f"{settings.api_v1_prefix}"
            "/connectors/shopify/launch/"
        )

        return urlunparse(
            parsed_redirect._replace(
                path=launch_path,
                params="",
                query=urlencode(
                    {
                        "state": state,
                        "shop": shop_domain,
                    }
                ),
                fragment="",
            )
        )

    async def start_authorization(
        self,
        session: AsyncSession,
        *,
        current_user: User,
        payload: ShopifyOAuthAuthorizeRequest,
    ) -> ShopifyOAuthStartResult:
        """Create a one-time state and return Shopify's consent URL."""

        organization = await organization_repository.get_by_id(
            session,
            payload.organization_id,
        )

        if organization is None or not organization.is_active:
            raise ShopifyOAuthPermissionError(
                "The selected organization is unavailable."
            )

        try:
            await organization_membership_service.require_roles(
                session,
                organization_id=payload.organization_id,
                user_id=current_user.id,
                roles={"owner", "admin"},
            )
        except MembershipPermissionError as exc:
            raise ShopifyOAuthPermissionError(
                "Only an organization owner or admin can connect Shopify."
            ) from exc

        connector = (
            await connector_definition_repository.get_by_key(
                session,
                "shopify",
            )
        )

        if (
            connector is None
            or not connector.is_active
            or connector.connector_type != "oauth"
        ):
            raise ShopifyOAuthProcessingError(
                "The Shopify OAuth connector is not registered or active."
            )

        shop_domain = shopify_oauth_client.normalize_shop_domain(
            payload.shop_domain
        )
        scopes = shopify_oauth_client.get_requested_scopes()

        raw_state = token_urlsafe(48)
        state_hash = self._state_hash(raw_state)

        ttl_minutes = max(
            2,
            settings.shopify_oauth_state_ttl_minutes,
        )
        expires_at = datetime.now(UTC) + timedelta(
            minutes=ttl_minutes
        )

        try:
            await (
                shopify_oauth_session_repository
                .expire_pending_sessions(
                    session,
                    organization_id=payload.organization_id,
                    initiated_by_user_id=current_user.id,
                    shop_domain=shop_domain,
                )
            )

            await shopify_oauth_session_repository.create(
                session,
                organization_id=payload.organization_id,
                initiated_by_user_id=current_user.id,
                state_hash=state_hash,
                shop_domain=shop_domain,
                requested_scopes=",".join(scopes),
                expires_at=expires_at,
            )

            await session.commit()

        except IntegrityError as exc:
            await session.rollback()

            raise ShopifyOAuthConflictError(
                "A Shopify authorization session could not be created."
            ) from exc

        authorization_url = (
            shopify_oauth_client.build_authorization_url(
                shop_domain=shop_domain,
                state=raw_state,
                scopes=scopes,
            )
        )
        launch_url = self._build_launch_url(
            state=raw_state,
            shop_domain=shop_domain,
        )

        return ShopifyOAuthStartResult(
            response=ShopifyOAuthAuthorizeResponse(
                authorization_url=authorization_url,
                launch_url=launch_url,
                shop_domain=shop_domain,
                expires_at=expires_at,
            ),
            signed_state_cookie=(
                shopify_oauth_client.sign_state_cookie(
                    raw_state
                )
            ),
        )


    async def prepare_launch(
        self,
        session: AsyncSession,
        *,
        state: str,
        shop: str,
    ) -> ShopifyOAuthLaunchResult:
        """Validate an unclaimed state and prepare Shopify navigation."""

        shop_domain = shopify_oauth_client.normalize_shop_domain(
            shop
        )
        state_hash = self._state_hash(state)
        oauth_session = (
            await shopify_oauth_session_repository.get_by_state_hash(
                session,
                state_hash,
            )
        )

        if oauth_session is None:
            raise ShopifyOAuthValidationError(
                "Shopify authorization state is unknown."
            )

        if oauth_session.shop_domain != shop_domain:
            raise ShopifyOAuthValidationError(
                "Shopify authorization store does not match."
            )

        if oauth_session.status != "pending":
            raise ShopifyOAuthValidationError(
                "Shopify authorization state is no longer active."
            )

        if oauth_session.expires_at <= datetime.now(UTC):
            raise ShopifyOAuthValidationError(
                "Shopify authorization state has expired."
            )

        scopes = tuple(
            scope.strip()
            for scope in oauth_session.requested_scopes.split(",")
            if scope.strip()
        )

        if not scopes:
            raise ShopifyOAuthProcessingError(
                "Shopify authorization scopes are unavailable."
            )

        authorization_url = (
            shopify_oauth_client.build_authorization_url(
                shop_domain=shop_domain,
                state=state,
                scopes=scopes,
            )
        )

        return ShopifyOAuthLaunchResult(
            authorization_url=authorization_url,
            signed_state_cookie=(
                shopify_oauth_client.sign_state_cookie(state)
            ),
        )

    async def complete_authorization(
        self,
        session: AsyncSession,
        *,
        raw_query: str,
        code: str,
        shop: str,
        state: str,
        timestamp: str,
        signed_state_cookie: str | None,
    ) -> ShopifyOAuthCallbackResult:
        """Validate Shopify's callback and persist an installation."""

        shopify_oauth_client.verify_callback_hmac(
            raw_query
        )
        shopify_oauth_client.verify_callback_timestamp(
            timestamp
        )

        shop_domain = shopify_oauth_client.normalize_shop_domain(
            shop
        )

        shopify_oauth_client.verify_state_cookie(
            state=state,
            signed_cookie=signed_state_cookie,
        )

        oauth_session = await self._claim_oauth_session(
            session,
            state=state,
            shop_domain=shop_domain,
        )

        # Keep the primary key as a plain UUID before any rollback.
        # SQLAlchemy expires ORM instances on rollback; accessing
        # oauth_session.id afterwards can otherwise trigger implicit
        # async I/O and raise MissingGreenlet.
        oauth_session_id = oauth_session.id

        try:
            await self._verify_callback_actor(
                session,
                oauth_session=oauth_session,
            )

            token_bundle = (
                await shopify_oauth_client
                .exchange_authorization_code(
                    shop_domain=shop_domain,
                    authorization_code=code,
                )
            )

            shop_identity = (
                await shopify_oauth_client.fetch_shop_identity(
                    shop_domain=shop_domain,
                    access_token=token_bundle.access_token,
                )
            )

            result = await self._persist_installation(
                session,
                oauth_session=oauth_session,
                token_bundle=token_bundle,
                shop_identity=shop_identity,
            )

        except (
            ShopifyOAuthError,
            ShopifyOAuthConflictError,
            ShopifyOAuthPermissionError,
            ShopifyOAuthProcessingError,
            CredentialEncryptionError,
            IntegrityError,
        ) as exc:
            error_message = str(exc)

            await session.rollback()

            await self._mark_failed(
                session,
                oauth_session_id=oauth_session_id,
                message=error_message,
            )

            if isinstance(
                exc,
                (
                    ShopifyOAuthConflictError,
                    ShopifyOAuthPermissionError,
                    ShopifyOAuthProcessingError,
                ),
            ):
                raise

            if isinstance(exc, ShopifyOAuthError):
                raise ShopifyOAuthProcessingError(
                    str(exc)
                ) from exc

            raise ShopifyOAuthProcessingError(
                "Shopify installation could not be saved."
            ) from exc

        await self._synchronize_capabilities(
            session,
            connection_id=result.connection_id,
        )

        return result

    async def _claim_oauth_session(
        self,
        session: AsyncSession,
        *,
        state: str,
        shop_domain: str,
    ) -> ShopifyOAuthSession:
        """Atomically claim a pending state to prevent callback replay."""

        state_hash = self._state_hash(state)

        oauth_session = (
            await shopify_oauth_session_repository
            .get_by_state_hash_for_update(
                session,
                state_hash,
            )
        )

        if oauth_session is None:
            raise ShopifyOAuthValidationError(
                "Shopify authorization state is unknown."
            )

        current_time = datetime.now(UTC)

        if oauth_session.expires_at <= current_time:
            oauth_session.status = "expired"
            oauth_session.error_message = (
                "The Shopify authorization session expired."
            )
            await session.commit()

            raise ShopifyOAuthValidationError(
                "Shopify authorization state has expired."
            )

        if oauth_session.status != "pending":
            await session.rollback()

            raise ShopifyOAuthValidationError(
                "Shopify authorization state was already used."
            )

        if oauth_session.shop_domain != shop_domain:
            await session.rollback()

            raise ShopifyOAuthValidationError(
                "Shopify callback store does not match the requested store."
            )

        oauth_session.status = "processing"
        oauth_session.consumed_at = current_time
        oauth_session.error_message = None

        await session.commit()
        await session.refresh(oauth_session)

        return oauth_session

    async def _verify_callback_actor(
        self,
        session: AsyncSession,
        *,
        oauth_session: ShopifyOAuthSession,
    ) -> None:
        """Re-check the initiating account and role before saving tokens."""

        user = await user_repository.get_by_id(
            session,
            oauth_session.initiated_by_user_id,
        )

        if user is None or not user.is_active:
            raise ShopifyOAuthPermissionError(
                "The user who started Shopify authorization is unavailable."
            )

        try:
            await organization_membership_service.require_roles(
                session,
                organization_id=oauth_session.organization_id,
                user_id=user.id,
                roles={"owner", "admin"},
            )
        except MembershipPermissionError as exc:
            raise ShopifyOAuthPermissionError(
                "Shopify authorization permission was revoked."
            ) from exc

    async def _persist_installation(
        self,
        session: AsyncSession,
        *,
        oauth_session: ShopifyOAuthSession,
        token_bundle: ShopifyTokenBundle,
        shop_identity: ShopifyShopIdentity,
    ) -> ShopifyOAuthCallbackResult:
        """Create or update the connection and encrypted credentials."""

        connector = (
            await connector_definition_repository.get_by_key(
                session,
                "shopify",
            )
        )

        if connector is None or not connector.is_active:
            raise ShopifyOAuthProcessingError(
                "The Shopify connector is unavailable."
            )

        base_url = f"https://{shop_identity.shop_domain}"

        connection = (
            await connected_system_repository
            .get_by_connector_and_external_identifier(
                session,
                connector_definition_id=connector.id,
                external_identifier=shop_identity.shop_domain,
            )
        )

        if (
            connection is not None
            and connection.organization_id
            != oauth_session.organization_id
        ):
            raise ShopifyOAuthConflictError(
                "This Shopify store is already connected "
                "to another organization."
            )

        if connection is None:
            connection = (
                await connected_system_repository
                .get_by_organization_connector_and_base_url(
                    session,
                    organization_id=oauth_session.organization_id,
                    connector_definition_id=connector.id,
                    base_url=base_url,
                )
            )

        if connection is None:
            connection_name = await self._resolve_connection_name(
                session,
                organization_id=oauth_session.organization_id,
                shop_name=shop_identity.shop_name,
                shop_domain=shop_identity.shop_domain,
            )

            connection = await connected_system_repository.create(
                session,
                organization_id=oauth_session.organization_id,
                connector_definition_id=connector.id,
                name=connection_name,
                external_identifier=shop_identity.shop_domain,
                base_url=base_url,
                settings={},
            )

        existing_credential = (
            await connection_credential_repository
            .get_by_connection_id(
                session,
                connection.id,
            )
        )

        existing_payload: dict[str, str] = {}

        if existing_credential is not None:
            try:
                existing_payload = (
                    credential_encryption_service
                    .decrypt_payload(
                        existing_credential.encrypted_payload
                    )
                )
            except CredentialEncryptionError:
                existing_payload = {}

        storefront_access_token = existing_payload.get(
            "storefront_access_token"
        )
        storefront_access_token_id = existing_payload.get(
            "storefront_access_token_id"
        )

        if (
            settings.shopify_create_storefront_token_on_install
            and not storefront_access_token
        ):
            storefront_token = (
                await shopify_oauth_client
                .create_storefront_access_token(
                    shop_domain=shop_identity.shop_domain,
                    access_token=token_bundle.access_token,
                )
            )

            storefront_access_token = (
                storefront_token.access_token
            )
            storefront_access_token_id = (
                storefront_token.token_id
            )

        credential_payload = self._build_credential_payload(
            token_bundle=token_bundle,
            shop_domain=shop_identity.shop_domain,
            storefront_access_token=storefront_access_token,
            storefront_access_token_id=(
                storefront_access_token_id
            ),
        )

        encrypted_payload = (
            credential_encryption_service.encrypt_payload(
                credential_payload
            )
        )

        if existing_credential is None:
            credential = (
                await connection_credential_repository.create(
                    session,
                    connected_system_id=connection.id,
                    credential_type="oauth2",
                    encrypted_payload=encrypted_payload,
                    credential_keys=sorted(
                        credential_payload.keys()
                    ),
                    expires_at=token_bundle.access_expires_at,
                )
            )
        else:
            credential = existing_credential
            credential.credential_type = "oauth2"
            credential.encrypted_payload = encrypted_payload
            credential.credential_keys = sorted(
                credential_payload.keys()
            )
            credential.expires_at = (
                token_bundle.access_expires_at
            )
            credential.last_rotated_at = datetime.now(UTC)
            credential.is_active = True

        del credential

        current_time = datetime.now(UTC)

        connection.external_identifier = (
            shop_identity.shop_domain
        )
        connection.base_url = base_url
        connection.status = "connected"
        connection.is_active = True
        connection.last_synced_at = current_time
        connection.settings = {
            **connection.settings,
            "shopify_shop_id": shop_identity.shop_id,
            "shopify_shop_domain": shop_identity.shop_domain,
            "shopify_granted_scopes": sorted(
                token_bundle.scopes
            ),
            "shopify_token_mode": (
                "expiring_offline"
                if token_bundle.access_expires_at is not None
                else "non_expiring_offline"
            ),
            "shopify_oauth_installed_at": (
                current_time.isoformat()
            ),
        }

        oauth_session_record = (
            await shopify_oauth_session_repository.get_by_id(
                session,
                oauth_session.id,
            )
        )

        if oauth_session_record is None:
            raise ShopifyOAuthProcessingError(
                "Shopify authorization session was not found."
            )

        oauth_session_record.status = "completed"
        oauth_session_record.connection_id = connection.id
        oauth_session_record.completed_at = current_time
        oauth_session_record.error_message = None

        await session.commit()
        await session.refresh(connection)

        return ShopifyOAuthCallbackResult(
            connection_id=connection.id,
            organization_id=connection.organization_id,
            shop_domain=shop_identity.shop_domain,
            shop_name=connection.name,
        )

    @staticmethod
    def _build_credential_payload(
        *,
        token_bundle: ShopifyTokenBundle,
        shop_domain: str,
        storefront_access_token: str | None,
        storefront_access_token_id: str | None,
    ) -> dict[str, str]:
        """Build the encrypted OAuth credential dictionary."""

        payload = {
            "access_token": token_bundle.access_token,
            "shop_domain": shop_domain,
            "scope": ",".join(sorted(token_bundle.scopes)),
            "token_mode": (
                "expiring_offline"
                if token_bundle.access_expires_at is not None
                else "non_expiring_offline"
            ),
        }

        if token_bundle.refresh_token is not None:
            payload["refresh_token"] = (
                token_bundle.refresh_token
            )

        if token_bundle.access_expires_at is not None:
            payload["access_token_expires_at"] = (
                token_bundle.access_expires_at.isoformat()
            )

        if token_bundle.refresh_expires_at is not None:
            payload["refresh_token_expires_at"] = (
                token_bundle.refresh_expires_at.isoformat()
            )

        if storefront_access_token:
            payload["storefront_access_token"] = (
                storefront_access_token
            )

        if storefront_access_token_id:
            payload["storefront_access_token_id"] = (
                storefront_access_token_id
            )

        return payload

    async def _resolve_connection_name(
        self,
        session: AsyncSession,
        *,
        organization_id: UUID,
        shop_name: str,
        shop_domain: str,
    ) -> str:
        """Return an organization-unique Shopify connection name."""

        candidates = [
            shop_name[:160],
            f"{shop_name} (Shopify)"[:160],
            f"{shop_name} ({shop_domain})"[:160],
        ]

        for candidate in candidates:
            existing = (
                await connected_system_repository.get_by_name(
                    session,
                    organization_id=organization_id,
                    name=candidate,
                )
            )

            if existing is None:
                return candidate

        fallback_suffix = token_urlsafe(6).replace("-", "")[:8]

        return (
            f"Shopify {shop_domain} {fallback_suffix}"
        )[:160]

    async def _mark_failed(
        self,
        session: AsyncSession,
        *,
        oauth_session_id: UUID,
        message: str,
    ) -> None:
        """Persist a safe failed status after callback processing."""

        oauth_session = (
            await shopify_oauth_session_repository.get_by_id(
                session,
                oauth_session_id,
            )
        )

        if oauth_session is None:
            return

        oauth_session.status = "failed"
        oauth_session.error_message = message[:2000]

        try:
            await session.commit()
        except Exception:
            await session.rollback()
            logger.exception(
                "Failed to persist Shopify OAuth failure state."
            )

    @staticmethod
    async def _synchronize_capabilities(
        session: AsyncSession,
        *,
        connection_id: UUID,
    ) -> None:
        """Create disabled capability policies after installation."""

        try:
            await (
                connection_capability_policy_service
                .synchronize(
                    session,
                    connection_id=connection_id,
                )
            )
        except (
            ConnectionNotFoundForPolicyError,
            ConnectionCapabilityPolicyConflictError,
        ):
            await session.rollback()
            logger.exception(
                "Shopify connected, but capability synchronization failed."
            )
        except Exception:
            await session.rollback()
            logger.exception(
                "Unexpected capability synchronization failure after "
                "Shopify installation."
            )


shopify_oauth_service = ShopifyOAuthService()