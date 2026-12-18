from __future__ import annotations

import hmac
import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlparse

import httpx

from app.core.config import settings


SHOPIFY_DOMAIN_PATTERN = re.compile(
    r"^[a-z0-9][a-z0-9-]*\.myshopify\.com$"
)


class ShopifyOAuthError(Exception):
    """Base error raised by Shopify OAuth operations."""


class ShopifyOAuthConfigurationError(ShopifyOAuthError):
    """Raised when Shopify application settings are incomplete."""


class ShopifyOAuthValidationError(ShopifyOAuthError):
    """Raised when an OAuth request fails validation."""


class ShopifyOAuthRemoteError(ShopifyOAuthError):
    """Raised when Shopify returns an invalid or failed response."""


@dataclass(frozen=True, slots=True)
class ShopifyTokenBundle:
    """Normalized Shopify offline-token response."""

    access_token: str
    refresh_token: str | None
    scopes: frozenset[str]
    access_expires_at: datetime | None
    refresh_expires_at: datetime | None


@dataclass(frozen=True, slots=True)
class ShopifyShopIdentity:
    """Verified Shopify shop identity."""

    shop_id: str
    shop_name: str
    shop_domain: str


@dataclass(frozen=True, slots=True)
class ShopifyStorefrontToken:
    """Storefront API token created through the Admin API."""

    token_id: str
    access_token: str


class ShopifyOAuthClient:
    """Implement Shopify authorization-code and token-refresh flows."""

    _shop_identity_query = """
    query EngagePilotShopifyOAuthVerification {
      shop {
        id
        name
        myshopifyDomain
      }
    }
    """

    _storefront_token_mutation = """
    mutation EngagePilotStorefrontAccessTokenCreate(
      $input: StorefrontAccessTokenInput!
    ) {
      storefrontAccessTokenCreate(input: $input) {
        storefrontAccessToken {
          id
          accessToken
          title
        }

        userErrors {
          field
          message
        }
      }
    }
    """

    @staticmethod
    def get_client_id() -> str:
        """Return the configured Shopify client ID."""

        client_id = (
            settings.shopify_client_id or ""
        ).strip()

        if not client_id:
            raise ShopifyOAuthConfigurationError(
                "SHOPIFY_CLIENT_ID is not configured."
            )

        return client_id

    @staticmethod
    def get_client_secret() -> str:
        """Return the configured Shopify client secret."""

        if settings.shopify_client_secret is None:
            raise ShopifyOAuthConfigurationError(
                "SHOPIFY_CLIENT_SECRET is not configured."
            )

        client_secret = (
            settings.shopify_client_secret
            .get_secret_value()
            .strip()
        )

        if not client_secret:
            raise ShopifyOAuthConfigurationError(
                "SHOPIFY_CLIENT_SECRET is empty."
            )

        return client_secret

    @staticmethod
    def get_redirect_uri() -> str:
        """Return the exact callback URL registered with Shopify."""

        redirect_uri = (
            settings.shopify_oauth_redirect_uri or ""
        ).strip()

        parsed_uri = urlparse(redirect_uri)

        if (
            parsed_uri.scheme not in {"http", "https"}
            or not parsed_uri.netloc
        ):
            raise ShopifyOAuthConfigurationError(
                "SHOPIFY_OAUTH_REDIRECT_URI must be an absolute URL."
            )

        if (
            settings.app_env.lower() != "development"
            and parsed_uri.scheme != "https"
        ):
            raise ShopifyOAuthConfigurationError(
                "Production Shopify callbacks must use HTTPS."
            )

        return redirect_uri

    @staticmethod
    def get_requested_scopes() -> tuple[str, ...]:
        """Return normalized, unique Shopify access scopes."""

        scopes = {
            scope.strip()
            for scope in settings.shopify_oauth_scopes.split(",")
            if scope.strip()
        }

        if not scopes:
            raise ShopifyOAuthConfigurationError(
                "SHOPIFY_OAUTH_SCOPES must contain at least one scope."
            )

        invalid_scopes = [
            scope
            for scope in scopes
            if not re.fullmatch(
                r"[a-z][a-z0-9_]{1,99}",
                scope,
            )
        ]

        if invalid_scopes:
            raise ShopifyOAuthConfigurationError(
                "SHOPIFY_OAUTH_SCOPES contains invalid scope names."
            )

        return tuple(sorted(scopes))

    @staticmethod
    def normalize_shop_domain(value: str) -> str:
        """Normalize a merchant URL or hostname to myshopify.com."""

        normalized_value = value.strip().lower()

        if not normalized_value:
            raise ShopifyOAuthValidationError(
                "Shopify store URL is required."
            )

        if "://" not in normalized_value:
            normalized_value = f"https://{normalized_value}"

        parsed_value = urlparse(normalized_value)

        if (
            parsed_value.scheme not in {"http", "https"}
            or not parsed_value.hostname
        ):
            raise ShopifyOAuthValidationError(
                "Enter a valid Shopify store URL."
            )

        try:
            parsed_port = parsed_value.port
        except ValueError as exc:
            raise ShopifyOAuthValidationError(
                "Shopify store URL contains an invalid port."
            ) from exc

        if (
            parsed_value.username
            or parsed_value.password
            or parsed_port is not None
            or parsed_value.query
            or parsed_value.fragment
        ):
            raise ShopifyOAuthValidationError(
                "Shopify store URL must contain only the store hostname."
            )

        if parsed_value.path not in {"", "/"}:
            raise ShopifyOAuthValidationError(
                "Shopify store URL must not include a path."
            )

        shop_domain = parsed_value.hostname.lower()

        if not SHOPIFY_DOMAIN_PATTERN.fullmatch(shop_domain):
            raise ShopifyOAuthValidationError(
                "Use the permanent store-name.myshopify.com address."
            )

        return shop_domain

    def build_authorization_url(
        self,
        *,
        shop_domain: str,
        state: str,
        scopes: tuple[str, ...],
    ) -> str:
        """Build Shopify's authorization-code URL."""

        query = urlencode(
            {
                "client_id": self.get_client_id(),
                "scope": ",".join(scopes),
                "redirect_uri": self.get_redirect_uri(),
                "state": state,
            }
        )

        return (
            f"https://{shop_domain}/admin/oauth/authorize?"
            f"{query}"
        )

    def sign_state_cookie(self, state: str) -> str:
        """Return a tamper-evident OAuth state cookie."""

        signature = hmac.new(
            self.get_client_secret().encode("utf-8"),
            f"engagepilot-shopify-state:{state}".encode("utf-8"),
            sha256,
        ).hexdigest()

        return f"{state}.{signature}"

    def verify_state_cookie(
        self,
        *,
        state: str,
        signed_cookie: str | None,
    ) -> None:
        """Validate the signed browser cookie against callback state."""

        if not settings.shopify_oauth_require_state_cookie:
            return

        if not signed_cookie:
            raise ShopifyOAuthValidationError(
                "Shopify authorization browser state is missing."
            )

        try:
            cookie_state, supplied_signature = (
                signed_cookie.rsplit(".", 1)
            )
        except ValueError as exc:
            raise ShopifyOAuthValidationError(
                "Shopify authorization browser state is invalid."
            ) from exc

        expected_cookie = self.sign_state_cookie(cookie_state)
        expected_signature = expected_cookie.rsplit(".", 1)[1]

        if not hmac.compare_digest(
            supplied_signature,
            expected_signature,
        ):
            raise ShopifyOAuthValidationError(
                "Shopify authorization browser state is invalid."
            )

        if not hmac.compare_digest(cookie_state, state):
            raise ShopifyOAuthValidationError(
                "Shopify authorization state does not match."
            )

    def verify_callback_hmac(self, raw_query: str) -> None:
        """Validate Shopify's HMAC over all callback parameters."""

        parsed_items = parse_qsl(
            raw_query,
            keep_blank_values=True,
        )

        supplied_hmac: str | None = None
        message_items: list[tuple[str, str]] = []

        for key, value in parsed_items:
            if key == "hmac":
                supplied_hmac = value
                continue

            if key == "signature":
                continue

            message_items.append((key, value))

        if not supplied_hmac:
            raise ShopifyOAuthValidationError(
                "Shopify callback HMAC is missing."
            )

        message = urlencode(
            sorted(message_items),
            doseq=True,
        )

        expected_hmac = hmac.new(
            self.get_client_secret().encode("utf-8"),
            message.encode("utf-8"),
            sha256,
        ).hexdigest()

        if not hmac.compare_digest(
            supplied_hmac,
            expected_hmac,
        ):
            raise ShopifyOAuthValidationError(
                "Shopify callback HMAC is invalid."
            )

    @staticmethod
    def verify_callback_timestamp(timestamp: str) -> None:
        """Reject stale or malformed callbacks."""

        try:
            callback_timestamp = int(timestamp)
        except (TypeError, ValueError) as exc:
            raise ShopifyOAuthValidationError(
                "Shopify callback timestamp is invalid."
            ) from exc

        current_timestamp = int(datetime.now(UTC).timestamp())
        tolerance = max(
            30,
            settings.shopify_oauth_timestamp_tolerance_seconds,
        )

        if abs(current_timestamp - callback_timestamp) > tolerance:
            raise ShopifyOAuthValidationError(
                "Shopify callback timestamp is outside the allowed window."
            )

    async def exchange_authorization_code(
        self,
        *,
        shop_domain: str,
        authorization_code: str,
    ) -> ShopifyTokenBundle:
        """Exchange a one-time code for an offline access token."""

        request_data = {
            "client_id": self.get_client_id(),
            "client_secret": self.get_client_secret(),
            "code": authorization_code,
        }

        if settings.shopify_use_expiring_offline_tokens:
            request_data["expiring"] = "1"

        return await self._request_token(
            shop_domain=shop_domain,
            request_data=request_data,
        )

    async def refresh_access_token(
        self,
        *,
        shop_domain: str,
        refresh_token: str,
    ) -> ShopifyTokenBundle:
        """Rotate an expiring Shopify offline token."""

        return await self._request_token(
            shop_domain=shop_domain,
            request_data={
                "client_id": self.get_client_id(),
                "client_secret": self.get_client_secret(),
                "grant_type": "refresh_token",
                "refresh_token": refresh_token,
            },
        )

    async def _request_token(
        self,
        *,
        shop_domain: str,
        request_data: dict[str, str],
    ) -> ShopifyTokenBundle:
        """Send a token request and validate Shopify's response."""

        endpoint = (
            f"https://{shop_domain}/admin/oauth/access_token"
        )

        try:
            async with httpx.AsyncClient(
                timeout=httpx.Timeout(
                    settings.connector_request_timeout_seconds
                ),
                follow_redirects=False,
            ) as client:
                response = await client.post(
                    endpoint,
                    headers={
                        "Accept": "application/json",
                    },
                    data=request_data,
                )

        except (
            httpx.ConnectError,
            httpx.ConnectTimeout,
            httpx.ReadTimeout,
            httpx.NetworkError,
        ) as exc:
            raise ShopifyOAuthRemoteError(
                "Shopify token service could not be reached."
            ) from exc

        if response.status_code != 200:
            raise ShopifyOAuthRemoteError(
                "Shopify rejected the authorization token request."
            )

        try:
            payload: Any = response.json()
        except ValueError as exc:
            raise ShopifyOAuthRemoteError(
                "Shopify returned an invalid token response."
            ) from exc

        if not isinstance(payload, dict):
            raise ShopifyOAuthRemoteError(
                "Shopify returned an invalid token response."
            )

        access_token = payload.get("access_token")
        scope_value = payload.get("scope")

        if (
            not isinstance(access_token, str)
            or not access_token.strip()
            or not isinstance(scope_value, str)
        ):
            raise ShopifyOAuthRemoteError(
                "Shopify token response is missing required fields."
            )

        scopes = frozenset(
            scope.strip()
            for scope in scope_value.split(",")
            if scope.strip()
        )

        requested_scopes = set(self.get_requested_scopes())

        def scope_is_satisfied(required_scope: str) -> bool:
            """Return whether Shopify granted the requested permission.

            Shopify can omit a read scope when the corresponding write scope
            is granted because write access already implies read access.
            """

            if required_scope in scopes:
                return True

            implied_write_scope: str | None = None

            if required_scope.startswith("read_"):
                implied_write_scope = (
                    "write_" + required_scope[len("read_"):]
                )
            elif required_scope.startswith(
                "unauthenticated_read_"
            ):
                implied_write_scope = (
                    "unauthenticated_write_"
                    + required_scope[
                        len("unauthenticated_read_") :
                    ]
                )
            elif required_scope.startswith("customer_read_"):
                implied_write_scope = (
                    "customer_write_"
                    + required_scope[len("customer_read_") :]
                )

            return (
                implied_write_scope is not None
                and implied_write_scope in scopes
            )

        missing_scopes = {
            scope
            for scope in requested_scopes
            if not scope_is_satisfied(scope)
        }

        if missing_scopes:
            missing_scope_list = ", ".join(
                sorted(missing_scopes)
            )

            raise ShopifyOAuthRemoteError(
                "Shopify did not grant all required app permissions. "
                f"Missing scopes: {missing_scope_list}"
            )

        current_time = datetime.now(UTC)
        access_expires_at: datetime | None = None
        refresh_expires_at: datetime | None = None

        expires_in = payload.get("expires_in")
        refresh_token = payload.get("refresh_token")
        refresh_expires_in = payload.get(
            "refresh_token_expires_in"
        )

        if expires_in is not None:
            if (
                not isinstance(expires_in, int)
                or isinstance(expires_in, bool)
                or expires_in <= 0
            ):
                raise ShopifyOAuthRemoteError(
                    "Shopify returned an invalid access-token lifetime."
                )

            access_expires_at = current_time + timedelta(
                seconds=expires_in
            )

        if refresh_expires_in is not None:
            if (
                not isinstance(refresh_expires_in, int)
                or isinstance(refresh_expires_in, bool)
                or refresh_expires_in <= 0
            ):
                raise ShopifyOAuthRemoteError(
                    "Shopify returned an invalid refresh-token lifetime."
                )

            refresh_expires_at = current_time + timedelta(
                seconds=refresh_expires_in
            )

        if settings.shopify_use_expiring_offline_tokens:
            if (
                access_expires_at is None
                or not isinstance(refresh_token, str)
                or not refresh_token.strip()
                or refresh_expires_at is None
            ):
                raise ShopifyOAuthRemoteError(
                    "Shopify did not return an expiring offline token."
                )

        normalized_refresh_token = (
            refresh_token.strip()
            if isinstance(refresh_token, str)
            and refresh_token.strip()
            else None
        )

        return ShopifyTokenBundle(
            access_token=access_token.strip(),
            refresh_token=normalized_refresh_token,
            scopes=scopes,
            access_expires_at=access_expires_at,
            refresh_expires_at=refresh_expires_at,
        )

    async def fetch_shop_identity(
        self,
        *,
        shop_domain: str,
        access_token: str,
    ) -> ShopifyShopIdentity:
        """Verify token ownership and return the actual Shopify shop."""

        payload = await self._admin_graphql(
            shop_domain=shop_domain,
            access_token=access_token,
            query=self._shop_identity_query,
            variables={},
        )

        data = payload.get("data")

        if not isinstance(data, dict):
            raise ShopifyOAuthRemoteError(
                "Shopify verification response did not include data."
            )

        shop = data.get("shop")

        if not isinstance(shop, dict):
            raise ShopifyOAuthRemoteError(
                "Shopify shop information was not returned."
            )

        shop_id = shop.get("id")
        shop_name = shop.get("name")
        verified_domain = shop.get("myshopifyDomain")

        if (
            not isinstance(shop_id, str)
            or not shop_id
            or not isinstance(shop_name, str)
            or not shop_name.strip()
            or not isinstance(verified_domain, str)
        ):
            raise ShopifyOAuthRemoteError(
                "Shopify returned incomplete shop information."
            )

        normalized_domain = self.normalize_shop_domain(
            verified_domain
        )

        if normalized_domain != shop_domain:
            raise ShopifyOAuthRemoteError(
                "Authorized Shopify store does not match the requested store."
            )

        return ShopifyShopIdentity(
            shop_id=shop_id,
            shop_name=" ".join(shop_name.split()),
            shop_domain=normalized_domain,
        )

    async def create_storefront_access_token(
        self,
        *,
        shop_domain: str,
        access_token: str,
    ) -> ShopifyStorefrontToken:
        """Create the Storefront API token required by commerce tools."""

        payload = await self._admin_graphql(
            shop_domain=shop_domain,
            access_token=access_token,
            query=self._storefront_token_mutation,
            variables={
                "input": {
                    "title": (
                        settings.shopify_storefront_token_title
                    ),
                }
            },
        )

        data = payload.get("data")

        if not isinstance(data, dict):
            raise ShopifyOAuthRemoteError(
                "Shopify storefront-token response did not include data."
            )

        operation = data.get(
            "storefrontAccessTokenCreate"
        )

        if not isinstance(operation, dict):
            raise ShopifyOAuthRemoteError(
                "Shopify did not return a storefront-token result."
            )

        user_errors = operation.get("userErrors")

        if isinstance(user_errors, list) and user_errors:
            safe_messages = [
                error.get("message")
                for error in user_errors[:3]
                if isinstance(error, dict)
                and isinstance(error.get("message"), str)
            ]

            raise ShopifyOAuthRemoteError(
                "; ".join(safe_messages)
                or "Shopify could not create Storefront API access."
            )

        token_data = operation.get("storefrontAccessToken")

        if not isinstance(token_data, dict):
            raise ShopifyOAuthRemoteError(
                "Shopify did not create a Storefront API token."
            )

        token_id = token_data.get("id")
        storefront_access_token = token_data.get(
            "accessToken"
        )

        if (
            not isinstance(token_id, str)
            or not token_id
            or not isinstance(storefront_access_token, str)
            or not storefront_access_token
        ):
            raise ShopifyOAuthRemoteError(
                "Shopify returned an invalid Storefront API token."
            )

        return ShopifyStorefrontToken(
            token_id=token_id,
            access_token=storefront_access_token,
        )

    async def _admin_graphql(
        self,
        *,
        shop_domain: str,
        access_token: str,
        query: str,
        variables: dict[str, Any],
    ) -> dict[str, Any]:
        """Send a validated Shopify Admin GraphQL request."""

        endpoint = (
            f"https://{shop_domain}/admin/api/"
            f"{settings.shopify_api_version}/graphql.json"
        )

        try:
            async with httpx.AsyncClient(
                timeout=httpx.Timeout(
                    settings.connector_request_timeout_seconds
                ),
                follow_redirects=False,
            ) as client:
                response = await client.post(
                    endpoint,
                    headers={
                        "Accept": "application/json",
                        "Content-Type": "application/json",
                        "X-Shopify-Access-Token": access_token,
                    },
                    json={
                        "query": query,
                        "variables": variables,
                    },
                )

        except (
            httpx.ConnectError,
            httpx.ConnectTimeout,
            httpx.ReadTimeout,
            httpx.NetworkError,
        ) as exc:
            raise ShopifyOAuthRemoteError(
                "Shopify Admin API could not be reached."
            ) from exc

        if response.status_code in {401, 403}:
            raise ShopifyOAuthRemoteError(
                "Shopify rejected the issued access token."
            )

        if response.status_code != 200:
            raise ShopifyOAuthRemoteError(
                "Shopify Admin API returned an unexpected response."
            )

        try:
            payload: Any = response.json()
        except ValueError as exc:
            raise ShopifyOAuthRemoteError(
                "Shopify Admin API returned invalid JSON."
            ) from exc

        if not isinstance(payload, dict):
            raise ShopifyOAuthRemoteError(
                "Shopify Admin API returned an invalid response."
            )

        errors = payload.get("errors")

        if isinstance(errors, list) and errors:
            messages = [
                error.get("message")
                for error in errors[:3]
                if isinstance(error, dict)
                and isinstance(error.get("message"), str)
            ]

            raise ShopifyOAuthRemoteError(
                "; ".join(messages)
                or "Shopify Admin API returned GraphQL errors."
            )

        return payload


shopify_oauth_client = ShopifyOAuthClient()