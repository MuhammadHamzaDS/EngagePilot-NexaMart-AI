from typing import Any
from urllib.parse import urljoin

import httpx

from app.connectors.base import (
    BaseConnectorAdapter,
    ConnectorActionResult,
    ConnectorVerificationResult,
)
from app.connectors.exceptions import (
    ConnectorAuthenticationError,
    ConnectorConfigurationError,
    ConnectorInputError,
    ConnectorNetworkError,
    ConnectorRemoteError,
)
from app.connectors.url_security import (
    validate_connector_url,
)
from app.core.config import settings
from app.models.connected_system import ConnectedSystem


class DjangoCommerceConnectorAdapter(
    BaseConnectorAdapter
):
    """Connect EngagePilot with Django commerce systems."""

    key = "django-commerce"

    @staticmethod
    def get_api_token(
        credentials: dict[str, str],
    ) -> str:
        """Return the Django integration API token."""

        api_token = credentials.get(
            "api_token",
            "",
        ).strip()

        if not api_token:
            raise ConnectorConfigurationError(
                "Django Commerce api_token is required."
            )

        return api_token

    @staticmethod
    def get_verified_customer_id(
        input_payload: dict[str, Any],
    ) -> str:
        """Return trusted customer identity injected by EngagePilot."""

        verified_customer_id = input_payload.get(
            "verified_customer_id"
        )

        if (
            not isinstance(
                verified_customer_id,
                str,
            )
            or not verified_customer_id.strip()
        ):
            raise ConnectorInputError(
                "A verified_customer_id is required for "
                "Django Commerce customer operations."
            )

        return verified_customer_id.strip()

    @staticmethod
    def validate_checkout_handoff_url(
        *,
        checkout_url: str,
        connection: ConnectedSystem,
    ) -> str:
        """
        Validate a checkout handoff URL.

        HTTPS is always accepted when the URL is structurally safe.
        Plain HTTP is accepted only for an exact loopback destination
        while EngagePilot is explicitly running in local-development
        mode with insecure/private connector access enabled.

        The connected store host is intentionally not used as the local
        checkout criterion. During local development the API connection
        may use a different private/loopback hostname than the browser
        checkout destination (for example 127.0.0.1 for the API and
        localhost for the frontend). Production still requires HTTPS.
        """

        # Keep the parameter in the universal adapter contract even
        # though URL safety is determined by the returned destination
        # plus explicit EngagePilot environment/security settings.
        _ = connection

        normalized_checkout_url = checkout_url.strip()

        try:
            parsed_checkout_url = httpx.URL(
                normalized_checkout_url
            )
        except Exception as exc:
            raise ConnectorRemoteError(
                "Django Commerce returned an invalid checkout URL."
            ) from exc

        checkout_host = (
            parsed_checkout_url.host or ""
        ).lower().rstrip(".")

        if (
            not checkout_host
            or parsed_checkout_url.userinfo
        ):
            raise ConnectorRemoteError(
                "Django Commerce returned an unsafe checkout URL."
            )

        if parsed_checkout_url.scheme == "https":
            return normalized_checkout_url

        if parsed_checkout_url.scheme != "http":
            raise ConnectorRemoteError(
                "Django Commerce returned an unsafe checkout URL."
            )

        loopback_hosts = {
            "localhost",
            "127.0.0.1",
            "::1",
        }

        if checkout_host not in loopback_hosts:
            raise ConnectorRemoteError(
                "Django Commerce returned an unsafe checkout URL."
            )

        normalized_app_env = str(
            settings.app_env or ""
        ).strip().lower()

        local_environment = normalized_app_env in {
            "development",
            "dev",
            "local",
            "test",
            "testing",
        }

        local_http_allowed = all(
            [
                local_environment,
                settings.debug,
                settings.allow_insecure_connector_http,
                settings.allow_private_connector_hosts,
            ]
        )

        if not local_http_allowed:
            raise ConnectorRemoteError(
                "Django Commerce returned an unsafe checkout URL."
            )

        return normalized_checkout_url

    @staticmethod
    async def build_remote_url(
        *,
        connection: ConnectedSystem,
        configured_path: Any,
        default_path: str,
    ) -> str:
        """Build and validate a Django integration URL."""

        if not connection.base_url:
            raise ConnectorConfigurationError(
                "Django Commerce connection requires a base_url."
            )

        if configured_path is None:
            configured_path = default_path

        if (
            not isinstance(configured_path, str)
            or not configured_path.startswith("/")
        ):
            raise ConnectorConfigurationError(
                "Django integration path must begin with '/'."
            )

        safe_base_url = await validate_connector_url(
            connection.base_url
        )

        return urljoin(
            f"{safe_base_url}/",
            configured_path.lstrip("/"),
        )

    @staticmethod
    async def perform_json_request(
        *,
        method: str,
        url: str,
        headers: dict[str, str],
        json_payload: dict[str, Any] | None,
    ) -> dict[str, Any]:
        """Send an HTTP request and return validated JSON."""

        request_arguments: dict[str, Any] = {
            "method": method,
            "url": url,
            "headers": headers,
        }

        if json_payload is not None:
            request_arguments["json"] = json_payload

        try:
            async with httpx.AsyncClient(
                timeout=httpx.Timeout(
                    settings.connector_request_timeout_seconds
                ),
                follow_redirects=False,
            ) as client:
                response = await client.request(
                    **request_arguments
                )

        except (
            httpx.ConnectError,
            httpx.ConnectTimeout,
            httpx.ReadTimeout,
            httpx.NetworkError,
        ) as exc:
            raise ConnectorNetworkError(
                "Django Commerce system could not be reached."
            ) from exc

        if response.status_code in {
            401,
            403,
        }:
            raise ConnectorAuthenticationError(
                "Django Commerce rejected the API token."
            )

        if response.status_code not in {
            200,
            201,
        }:
            raise ConnectorRemoteError(
                "Django Commerce returned an unexpected "
                f"HTTP status: {response.status_code}."
            )

        try:
            response_payload: Any = response.json()

        except ValueError as exc:
            raise ConnectorRemoteError(
                "Django Commerce returned invalid JSON."
            ) from exc

        if not isinstance(response_payload, dict):
            raise ConnectorRemoteError(
                "Django Commerce returned an invalid response."
            )

        return response_payload

    async def create_whatsapp_flow_session(
        self,
        *,
        connection: ConnectedSystem,
        credentials: dict[str, str],
        phone_number_id: str,
        wa_id: str,
    ) -> str:
        """Create a short-lived WhatsApp Flow session."""

        if (
            not phone_number_id.isascii()
            or not phone_number_id.isdecimal()
            or not 1 <= len(phone_number_id) <= 64
        ):
            raise ValueError("Invalid WhatsApp business phone ID")

        if (
            not wa_id.isascii()
            or not wa_id.isdecimal()
            or not 7 <= len(wa_id) <= 32
        ):
            raise ValueError("Invalid WhatsApp customer ID")

        api_token = self.get_api_token(credentials)

        url = await self.build_remote_url(
            connection=connection,
            configured_path=None,
            default_path="/api/whatsapp/flows/session/create/",
        )

        headers = {
            "Accept": "application/json",
            "Authorization": f"Bearer {api_token}",
            "X-EngagePilot-Connection-ID": str(connection.id),
        }

        result = await self.perform_json_request(
            method="POST",
            url=url,
            headers=headers,
            json_payload={
                "phone_number_id": phone_number_id,
                "wa_id": wa_id,
            },
        )

        flow_token = result.get("flow_token")

        if (
            not isinstance(flow_token, str)
            or not 32 <= len(flow_token) <= 128
        ):
            raise ValueError(
                "Django returned an invalid Flow session response."
            )

        return flow_token

    async def verify(
        self,
        *,
        connection: ConnectedSystem,
        credentials: dict[str, str],
    ) -> ConnectorVerificationResult:
        """Verify a compatible Django Commerce integration."""

        api_token = self.get_api_token(
            credentials
        )

        verification_url = await self.build_remote_url(
            connection=connection,
            configured_path=connection.settings.get(
                "verification_path"
            ),
            default_path=(
                "/api/integrations/engagepilot/health/"
            ),
        )

        headers = {
            "Accept": "application/json",
            "Authorization": f"Bearer {api_token}",
            "X-EngagePilot-Connection-ID": str(
                connection.id
            ),
        }

        response_payload = await self.perform_json_request(
            method="GET",
            url=verification_url,
            headers=headers,
            json_payload=None,
        )

        remote_status = response_payload.get(
            "status"
        )

        if remote_status not in {
            "ready",
            "healthy",
            "ok",
        }:
            raise ConnectorRemoteError(
                "Django Commerce reported that it is not ready."
            )

        external_identifier = response_payload.get(
            "external_identifier"
        )

        display_name = response_payload.get(
            "name"
        )

        if (
            external_identifier is not None
            and not isinstance(external_identifier, str)
        ):
            raise ConnectorRemoteError(
                "Django Commerce returned an invalid "
                "external_identifier."
            )

        if (
            display_name is not None
            and not isinstance(display_name, str)
        ):
            raise ConnectorRemoteError(
                "Django Commerce returned an invalid name."
            )

        return ConnectorVerificationResult(
            external_identifier=(
                external_identifier
                or connection.external_identifier
                or str(connection.id)
            ),
            display_name=(
                display_name
                or connection.name
            ),
            message=(
                "Django Commerce connection "
                "verified successfully."
            ),
            metadata={
                "system": response_payload.get(
                    "system",
                    "django-commerce",
                ),
                "verification_url": verification_url,
            },
        )

    async def add_cart_item(
        self,
        *,
        connection: ConnectedSystem,
        credentials: dict[str, str],
        input_payload: dict[str, Any],
        connector_configuration: dict[str, Any],
    ) -> ConnectorActionResult:
        """Add an item through the Django integration API.

        ``cart_id`` is intentionally optional for the first add-to-cart
        operation. The Django integration owns cart creation/resolution for
        the verified customer when no cart reference is supplied.
        """

        api_token = self.get_api_token(
            credentials
        )

        verified_customer_id = (
            self.get_verified_customer_id(
                input_payload
            )
        )

        raw_cart_id = input_payload.get(
            "cart_id"
        )
        raw_item_id = input_payload.get(
            "item_id"
        )
        quantity = input_payload.get(
            "quantity"
        )

        if raw_cart_id is None:
            cart_id: str | None = None
        elif (
            isinstance(raw_cart_id, str)
            and raw_cart_id.strip()
        ):
            cart_id = raw_cart_id.strip()
        else:
            raise ConnectorInputError(
                "A valid cart_id is required when one is provided."
            )

        if (
            not isinstance(raw_item_id, str)
            or not raw_item_id.strip()
        ):
            raise ConnectorInputError(
                "A valid item_id is required."
            )

        item_id = raw_item_id.strip()

        if (
            not isinstance(quantity, int)
            or isinstance(quantity, bool)
            or quantity < 1
        ):
            raise ConnectorInputError(
                "Quantity must be a positive integer."
            )

        execution_url = await self.build_remote_url(
            connection=connection,
            configured_path=connector_configuration.get(
                "execution_path"
            ),
            default_path=(
                "/api/integrations/engagepilot/"
                "capabilities/cart/add-item/"
            ),
        )

        headers = {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_token}",
            "X-EngagePilot-Connection-ID": str(
                connection.id
            ),
        }

        remote_payload: dict[str, Any] = {
            "verified_customer_id": verified_customer_id,
            "cart_id": cart_id,
            "product_id": item_id,
            "quantity": quantity,
        }

        response_payload = await self.perform_json_request(
            method="POST",
            url=execution_url,
            headers=headers,
            json_payload=remote_payload,
        )

        raw_cart = response_payload.get(
            "cart"
        )

        if not isinstance(raw_cart, dict):
            raise ConnectorRemoteError(
                "Django Commerce returned an invalid cart."
            )

        normalized_cart = self.normalize_django_cart(
            raw_cart
        )

        message = response_payload.get(
            "message"
        )

        if not isinstance(message, str):
            message = (
                "Item added to the Django Commerce "
                "cart successfully."
            )

        return ConnectorActionResult(
            message=message,
            output_payload={
                **response_payload,
                "cart": normalized_cart,
                "cart_id": normalized_cart[
                    "cart_id"
                ],
                "lines": normalized_cart[
                    "lines"
                ],
                "line_count": normalized_cart[
                    "line_count"
                ],
                "total_quantity": normalized_cart[
                    "total_quantity"
                ],
                "subtotal_amount": normalized_cart[
                    "subtotal_amount"
                ],
                "total_amount": normalized_cart[
                    "total_amount"
                ],
                "currency": normalized_cart[
                    "currency"
                ],
                "checkout_url": normalized_cart[
                    "checkout_url"
                ],
                "has_more_lines": normalized_cart[
                    "has_more_lines"
                ],
                "item_id": item_id,
                "quantity_added": quantity,
            },
        )

    @staticmethod
    def normalize_django_cart(
        cart: dict[str, Any],
    ) -> dict[str, Any]:
        """Convert a Django commerce cart into common format."""

        cart_id = cart.get(
            "cart_id",
            cart.get("id"),
        )

        if cart_id is None:
            raise ConnectorRemoteError(
                "Django Commerce did not return a cart identifier."
            )

        raw_lines = cart.get(
            "lines",
            cart.get("items", []),
        )

        if not isinstance(raw_lines, list):
            raise ConnectorRemoteError(
                "Django Commerce returned invalid cart lines."
            )

        normalized_lines: list[
            dict[str, Any]
        ] = []

        for raw_line in raw_lines:
            if not isinstance(raw_line, dict):
                continue

            line_id = raw_line.get(
                "line_id",
                raw_line.get("id"),
            )

            if line_id is None:
                continue

            product = raw_line.get("product")

            if not isinstance(product, dict):
                product = {}

            variant = raw_line.get("variant")

            if not isinstance(variant, dict):
                variant = {}

            quantity = raw_line.get(
                "quantity",
                0,
            )

            if (
                not isinstance(quantity, int)
                or isinstance(quantity, bool)
                or quantity < 0
            ):
                quantity = 0

            product_title = (
                raw_line.get(
                    "product_title"
                )
                or product.get("title")
                or product.get("name")
                or raw_line.get("title")
                or raw_line.get("name")
            )

            variant_title = (
                raw_line.get(
                    "variant_title"
                )
                or variant.get("title")
                or variant.get("name")
            )

            normalized_lines.append(
                {
                    "line_id": str(line_id),
                    "quantity": quantity,
                    "merchandise_id": (
                        raw_line.get(
                            "merchandise_id"
                        )
                        or variant.get(
                            "external_id"
                        )
                        or variant.get("id")
                        or raw_line.get(
                            "variant_id"
                        )
                    ),
                    "product_id": (
                        raw_line.get(
                            "product_id"
                        )
                        or product.get(
                            "external_id"
                        )
                        or product.get("id")
                    ),
                    "product_title": product_title,
                    "product_handle": (
                        raw_line.get(
                            "product_handle"
                        )
                        or product.get("handle")
                        or product.get("slug")
                    ),
                    "variant_title": variant_title,
                    "sku": (
                        raw_line.get("sku")
                        or variant.get("sku")
                    ),
                    "unit_price": (
                        raw_line.get(
                            "unit_price"
                        )
                        or raw_line.get("price")
                    ),
                    "line_total": (
                        raw_line.get(
                            "line_total"
                        )
                        or raw_line.get(
                            "total_price"
                        )
                    ),
                    "currency": (
                        raw_line.get(
                            "currency"
                        )
                        or cart.get(
                            "currency"
                        )
                    ),
                    "can_remove": (
                        raw_line.get(
                            "can_remove",
                            True,
                        )
                        is not False
                    ),
                    "can_update_quantity": (
                        raw_line.get(
                            "can_update_quantity",
                            True,
                        )
                        is not False
                    ),
                }
            )

        raw_total_quantity = cart.get(
            "total_quantity"
        )

        if (
            isinstance(raw_total_quantity, int)
            and not isinstance(
                raw_total_quantity,
                bool,
            )
            and raw_total_quantity >= 0
        ):
            total_quantity = (
                raw_total_quantity
            )
        else:
            total_quantity = sum(
                line["quantity"]
                for line in normalized_lines
            )

        return {
            "cart_id": str(cart_id),
            "total_quantity": total_quantity,
            "checkout_url": cart.get(
                "checkout_url"
            ),
            "subtotal_amount": cart.get(
                "subtotal_amount",
                cart.get("subtotal"),
            ),
            "total_amount": cart.get(
                "total_amount",
                cart.get("total"),
            ),
            "currency": cart.get(
                "currency"
            ),
            "lines": normalized_lines,
            "line_count": len(
                normalized_lines
            ),
            "has_more_lines": False,
        }

    async def _perform_cart_action(
        self,
        *,
        connection: ConnectedSystem,
        credentials: dict[str, str],
        connector_configuration: dict[str, Any],
        configuration_key: str,
        default_path: str,
        payload: dict[str, Any],
    ) -> ConnectorActionResult:
        """Execute one Django cart integration action."""

        api_token = self.get_api_token(
            credentials
        )

        execution_url = await self.build_remote_url(
            connection=connection,
            configured_path=connector_configuration.get(
                configuration_key
            ),
            default_path=default_path,
        )

        headers = {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_token}",
            "X-EngagePilot-Connection-ID": str(
                connection.id
            ),
        }

        response_payload = await self.perform_json_request(
            method="POST",
            url=execution_url,
            headers=headers,
            json_payload=payload,
        )

        raw_cart = response_payload.get(
            "cart",
            response_payload,
        )

        if not isinstance(raw_cart, dict):
            raise ConnectorRemoteError(
                "Django Commerce returned an invalid cart."
            )

        normalized_cart = self.normalize_django_cart(
            raw_cart
        )

        message = response_payload.get(
            "message"
        )

        if not isinstance(message, str):
            message = (
                "Django Commerce cart operation "
                "completed successfully."
            )

        return ConnectorActionResult(
            message=message,
            output_payload={
                "cart": normalized_cart,
                "cart_id": normalized_cart[
                    "cart_id"
                ],
                **normalized_cart,
            },
        )

    async def get_cart(
        self,
        *,
        connection: ConnectedSystem,
        credentials: dict[str, str],
        input_payload: dict[str, Any],
        connector_configuration: dict[str, Any],
    ) -> ConnectorActionResult:
        """Read a verified customer's live Django Commerce cart.

        Missing ``cart_id`` means "resolve this verified customer's current
        cart". The private ``current`` sentinel preserves the existing
        Django integration request shape while the store backend resolves
        ownership from verified customer identity.
        """

        raw_cart_id = input_payload.get(
            "cart_id"
        )

        verified_customer_id = (
            self.get_verified_customer_id(
                input_payload
            )
        )

        if raw_cart_id is None:
            remote_cart_reference = "current"
        elif (
            isinstance(raw_cart_id, str)
            and raw_cart_id.strip()
        ):
            remote_cart_reference = raw_cart_id.strip()
        else:
            raise ConnectorInputError(
                "A valid cart_id is required when one is provided."
            )

        return await self._perform_cart_action(
            connection=connection,
            credentials=credentials,
            connector_configuration=(
                connector_configuration
            ),
            configuration_key="get_path",
            default_path=(
                "/api/integrations/engagepilot/"
                "capabilities/cart/get/"
            ),
            payload={
                "verified_customer_id": (
                    verified_customer_id
                ),
                "cart_id": remote_cart_reference,
            },
        )

    async def remove_cart_item(
        self,
        *,
        connection: ConnectedSystem,
        credentials: dict[str, str],
        input_payload: dict[str, Any],
        connector_configuration: dict[str, Any],
    ) -> ConnectorActionResult:
        """Remove one trusted Django cart line."""

        cart_id = input_payload.get(
            "cart_id"
        )
        line_id = input_payload.get(
            "line_id"
        )
        verified_customer_id = (
            self.get_verified_customer_id(
                input_payload
            )
        )

        if (
            not isinstance(cart_id, str)
            or not cart_id.strip()
            or not isinstance(line_id, str)
            or not line_id.strip()
        ):
            raise ConnectorInputError(
                "A valid cart_id and trusted line_id "
                "are required."
            )

        result = await self._perform_cart_action(
            connection=connection,
            credentials=credentials,
            connector_configuration=(
                connector_configuration
            ),
            configuration_key="remove_item_path",
            default_path=(
                "/api/integrations/engagepilot/"
                "capabilities/cart/remove-item/"
            ),
            payload={
                "verified_customer_id": (
                    verified_customer_id
                ),
                "cart_id": cart_id.strip(),
                "line_id": line_id.strip(),
            },
        )

        return ConnectorActionResult(
            message=result.message,
            output_payload={
                **result.output_payload,
                "removed_line_id": (
                    line_id.strip()
                ),
            },
        )

    async def update_cart_item_quantity(
        self,
        *,
        connection: ConnectedSystem,
        credentials: dict[str, str],
        input_payload: dict[str, Any],
        connector_configuration: dict[str, Any],
    ) -> ConnectorActionResult:
        """Update one trusted Django cart-line quantity."""

        cart_id = input_payload.get(
            "cart_id"
        )
        line_id = input_payload.get(
            "line_id"
        )
        quantity = input_payload.get(
            "quantity"
        )
        verified_customer_id = (
            self.get_verified_customer_id(
                input_payload
            )
        )

        if (
            not isinstance(cart_id, str)
            or not cart_id.strip()
            or not isinstance(line_id, str)
            or not line_id.strip()
        ):
            raise ConnectorInputError(
                "A valid cart_id and trusted line_id "
                "are required."
            )

        if (
            not isinstance(quantity, int)
            or isinstance(quantity, bool)
            or quantity < 1
        ):
            raise ConnectorInputError(
                "Quantity must be a positive integer."
            )

        result = await self._perform_cart_action(
            connection=connection,
            credentials=credentials,
            connector_configuration=(
                connector_configuration
            ),
            configuration_key="update_quantity_path",
            default_path=(
                "/api/integrations/engagepilot/"
                "capabilities/cart/update-quantity/"
            ),
            payload={
                "verified_customer_id": (
                    verified_customer_id
                ),
                "cart_id": cart_id.strip(),
                "line_id": line_id.strip(),
                "quantity": quantity,
            },
        )

        return ConnectorActionResult(
            message=result.message,
            output_payload={
                **result.output_payload,
                "updated_line_id": (
                    line_id.strip()
                ),
                "updated_quantity": quantity,
            },
        )

    async def clear_cart(
        self,
        *,
        connection: ConnectedSystem,
        credentials: dict[str, str],
        input_payload: dict[str, Any],
        connector_configuration: dict[str, Any],
    ) -> ConnectorActionResult:
        """Clear a confirmed customer-owned Django cart snapshot."""

        cart_id = input_payload.get(
            "cart_id"
        )
        expected_line_ids = input_payload.get(
            "expected_line_ids"
        )
        verified_customer_id = (
            self.get_verified_customer_id(
                input_payload
            )
        )

        if (
            not isinstance(cart_id, str)
            or not cart_id.strip()
        ):
            raise ConnectorInputError(
                "A valid cart_id is required."
            )

        if not isinstance(
            expected_line_ids,
            list,
        ):
            raise ConnectorInputError(
                "A trusted cart snapshot is required."
            )

        return await self._perform_cart_action(
            connection=connection,
            credentials=credentials,
            connector_configuration=(
                connector_configuration
            ),
            configuration_key="clear_path",
            default_path=(
                "/api/integrations/engagepilot/"
                "capabilities/cart/clear/"
            ),
            payload={
                "verified_customer_id": (
                    verified_customer_id
                ),
                "cart_id": cart_id.strip(),
                "expected_line_ids": (
                    expected_line_ids
                ),
            },
        )


    async def update_inventory(
        self,
        *,
        connection: ConnectedSystem,
        credentials: dict[str, str],
        input_payload: dict[str, Any],
        connector_configuration: dict[str, Any],
    ) -> ConnectorActionResult:
        """Set inventory through the Django integration API."""

        api_token = self.get_api_token(
            credentials
        )

        item_id = input_payload.get(
            "item_id"
        )
        quantity = input_payload.get(
            "quantity"
        )
        location_id = input_payload.get(
            "location_id"
        )

        if (
            not isinstance(
                item_id,
                str,
            )
            or not item_id.strip()
        ):
            raise ConnectorInputError(
                "A valid item_id is required."
            )

        item_id = item_id.strip()

        if (
            not isinstance(
                quantity,
                int,
            )
            or isinstance(
                quantity,
                bool,
            )
            or quantity < 0
        ):
            raise ConnectorInputError(
                "quantity must be a whole number greater "
                "than or equal to zero."
            )

        if location_id is not None:
            if (
                not isinstance(
                    location_id,
                    str,
                )
                or not location_id.strip()
            ):
                raise ConnectorInputError(
                    "location_id must be a valid string when provided."
                )

            location_id = location_id.strip()

        execution_url = await self.build_remote_url(
            connection=connection,
            configured_path=(
                connector_configuration.get(
                    "execution_path"
                )
            ),
            default_path=(
                "/api/integrations/engagepilot/"
                "capabilities/inventory/update/"
            ),
        )

        headers = {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_token}",
            "X-EngagePilot-Connection-ID": str(
                connection.id
            ),
        }

        remote_payload: dict[str, Any] = {
            "item_id": item_id,
            "quantity": quantity,
            "location_id": location_id,
        }

        response_payload = await self.perform_json_request(
            method="POST",
            url=execution_url,
            headers=headers,
            json_payload=remote_payload,
        )

        returned_item_id = response_payload.get(
            "item_id",
            item_id,
        )

        if str(
            returned_item_id
        ).strip() != item_id:
            raise ConnectorRemoteError(
                "Django Commerce returned an inventory update "
                "for a different item."
            )

        updated_quantity = response_payload.get(
            "updated_quantity",
            response_payload.get(
                "quantity_available"
            ),
        )

        if (
            not isinstance(
                updated_quantity,
                int,
            )
            or isinstance(
                updated_quantity,
                bool,
            )
            or updated_quantity < 0
        ):
            raise ConnectorRemoteError(
                "Django Commerce returned an invalid updated "
                "inventory quantity."
            )

        if updated_quantity != quantity:
            raise ConnectorRemoteError(
                "Django Commerce did not set inventory to the "
                "requested quantity."
            )

        quantity_available = response_payload.get(
            "quantity_available",
            updated_quantity,
        )

        if (
            not isinstance(
                quantity_available,
                int,
            )
            or isinstance(
                quantity_available,
                bool,
            )
            or quantity_available < 0
        ):
            raise ConnectorRemoteError(
                "Django Commerce returned an invalid available "
                "inventory quantity."
            )

        previous_quantity = response_payload.get(
            "previous_quantity"
        )

        if previous_quantity is not None and (
            not isinstance(
                previous_quantity,
                int,
            )
            or isinstance(
                previous_quantity,
                bool,
            )
            or previous_quantity < 0
        ):
            raise ConnectorRemoteError(
                "Django Commerce returned an invalid previous "
                "inventory quantity."
            )

        changed = response_payload.get(
            "changed"
        )

        if changed is not None and not isinstance(
            changed,
            bool,
        ):
            raise ConnectorRemoteError(
                "Django Commerce returned an invalid inventory "
                "change flag."
            )

        available_for_sale = response_payload.get(
            "available_for_sale"
        )

        if (
            available_for_sale is not None
            and not isinstance(
                available_for_sale,
                bool,
            )
        ):
            raise ConnectorRemoteError(
                "Django Commerce returned an invalid "
                "available_for_sale value."
            )

        currently_not_in_stock = response_payload.get(
            "currently_not_in_stock",
            False,
        )

        if not isinstance(
            currently_not_in_stock,
            bool,
        ):
            currently_not_in_stock = False

        stock_status = response_payload.get(
            "stock_status"
        )

        if not isinstance(
            stock_status,
            str,
        ) or not stock_status.strip():
            stock_status = self.resolve_inventory_status(
                available_for_sale=available_for_sale,
                currently_not_in_stock=(
                    currently_not_in_stock
                ),
                quantity_available=quantity_available,
            )

        message = response_payload.get(
            "message"
        )

        if not isinstance(
            message,
            str,
        ) or not message.strip():
            message = (
                "Django Commerce inventory updated successfully."
            )

        return ConnectorActionResult(
            message=message,
            output_payload={
                **response_payload,
                "item_id": item_id,
                "requested_quantity": quantity,
                "quantity_available": quantity_available,
                "quantity_known": True,
                "available_for_sale": available_for_sale,
                "currently_not_in_stock": (
                    currently_not_in_stock
                ),
                "can_fulfill_requested_quantity": (
                    quantity_available >= quantity
                ),
                "stock_status": stock_status,
                "location_id": location_id,
                "updated_quantity": updated_quantity,
            },
        )

    @staticmethod
    def validate_remote_customer_identity(
        *,
        trusted_customer_id: str,
        remote_customer_id: Any,
    ) -> str | None:
        """
        Validate an optional customer identifier returned by Django.

        The local Django integration currently returns the numeric
        customer ID while EngagePilot stores the namespaced identifier
        (for example, ``customer:3``). Both representations are accepted
        only when they refer to the same trusted customer.
        """

        if remote_customer_id is None:
            return None

        if not isinstance(remote_customer_id, str):
            remote_customer_id = str(
                remote_customer_id
            )

        normalized_remote_id = (
            remote_customer_id.strip()
        )

        if not normalized_remote_id:
            raise ConnectorRemoteError(
                "Django Commerce returned an invalid "
                "verified customer identifier."
            )

        accepted_customer_ids = {
            trusted_customer_id,
        }

        if trusted_customer_id.startswith(
            "customer:"
        ):
            customer_suffix = (
                trusted_customer_id.split(
                    ":",
                    1,
                )[1].strip()
            )

            if customer_suffix:
                accepted_customer_ids.add(
                    customer_suffix
                )

        if (
            normalized_remote_id
            not in accepted_customer_ids
        ):
            raise ConnectorRemoteError(
                "Django Commerce returned data for a "
                "different verified customer."
            )

        return normalized_remote_id

    @staticmethod
    def validate_django_order(
        order: Any,
    ) -> dict[str, Any]:
        """Validate one normalized order returned by Django."""

        if not isinstance(order, dict):
            raise ConnectorRemoteError(
                "Django Commerce returned an invalid order."
            )

        order_id = order.get(
            "order_id"
        )

        if (
            not isinstance(order_id, str)
            or not order_id.strip()
        ):
            raise ConnectorRemoteError(
                "Django Commerce returned an order "
                "without a valid order_id."
            )

        order_name = order.get(
            "order_name"
        )

        if (
            not isinstance(order_name, str)
            or not order_name.strip()
        ):
            raise ConnectorRemoteError(
                "Django Commerce returned an order "
                "without a valid order_name."
            )

        return {
            **order,
            "order_id": order_id.strip(),
            "order_name": order_name.strip(),
        }

    async def list_orders(
        self,
        *,
        connection: ConnectedSystem,
        credentials: dict[str, str],
        input_payload: dict[str, Any],
        connector_configuration: dict[str, Any],
    ) -> ConnectorActionResult:
        """
        List recent orders belonging only to the verified customer.
        """

        api_token = self.get_api_token(
            credentials
        )

        verified_customer_id = (
            self.get_verified_customer_id(
                input_payload
            )
        )

        limit = input_payload.get(
            "limit",
            10,
        )

        if (
            not isinstance(limit, int)
            or isinstance(limit, bool)
        ):
            limit = 10

        limit = max(
            1,
            min(
                25,
                limit,
            ),
        )

        include_cancelled = (
            input_payload.get(
                "include_cancelled"
            )
            is True
        )

        execution_url = await self.build_remote_url(
            connection=connection,
            configured_path=(
                connector_configuration.get(
                    "list_path"
                )
            ),
            default_path=(
                "/api/integrations/engagepilot/"
                "capabilities/orders/list/"
            ),
        )

        headers = {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_token}",
            "X-EngagePilot-Connection-ID": str(
                connection.id
            ),
        }

        response_payload = (
            await self.perform_json_request(
                method="POST",
                url=execution_url,
                headers=headers,
                json_payload={
                    "verified_customer_id": (
                        verified_customer_id
                    ),
                    "limit": limit,
                    "include_cancelled": (
                        include_cancelled
                    ),
                },
            )
        )

        remote_customer_id = (
            self.validate_remote_customer_identity(
                trusted_customer_id=(
                    verified_customer_id
                ),
                remote_customer_id=(
                    response_payload.get(
                        "verified_customer_id"
                    )
                ),
            )
        )

        raw_orders = response_payload.get(
            "orders"
        )

        if not isinstance(raw_orders, list):
            raise ConnectorRemoteError(
                "Django Commerce response must include "
                "an orders list."
            )

        orders = [
            self.validate_django_order(
                order
            )
            for order in raw_orders
        ]

        raw_count = response_payload.get(
            "count"
        )

        count = (
            raw_count
            if (
                isinstance(raw_count, int)
                and not isinstance(
                    raw_count,
                    bool,
                )
                and raw_count >= 0
            )
            else len(orders)
        )

        if count != len(orders):
            count = len(orders)

        raw_cancellable_count = (
            response_payload.get(
                "cancellable_count"
            )
        )

        calculated_cancellable_count = sum(
            1
            for order in orders
            if (
                order.get(
                    "potentially_cancellable"
                )
                is True
                and order.get(
                    "is_cancelled"
                )
                is not True
            )
        )

        cancellable_count = (
            raw_cancellable_count
            if (
                isinstance(
                    raw_cancellable_count,
                    int,
                )
                and not isinstance(
                    raw_cancellable_count,
                    bool,
                )
                and raw_cancellable_count
                == calculated_cancellable_count
            )
            else calculated_cancellable_count
        )

        message = response_payload.get(
            "message"
        )

        if not isinstance(message, str):
            message = (
                "Customer orders retrieved successfully."
            )

        output_payload = {
            **response_payload,
            "verified_customer_id": (
                verified_customer_id
            ),
            "orders": orders,
            "count": count,
            "cancellable_count": (
                cancellable_count
            ),
            "include_cancelled": (
                include_cancelled
            ),
        }

        if remote_customer_id is not None:
            output_payload[
                "remote_verified_customer_id"
            ] = remote_customer_id

        return ConnectorActionResult(
            message=message,
            output_payload=output_payload,
        )

    async def resolve_customer_order(
        self,
        *,
        connection: ConnectedSystem,
        credentials: dict[str, str],
        input_payload: dict[str, Any],
        connector_configuration: dict[str, Any],
    ) -> ConnectorActionResult:
        """
        Resolve one order only inside the verified customer's orders.

        The Django backend performs the ownership check. EngagePilot
        additionally requires the response to explicitly confirm that
        ownership was verified before the order can be used by a write
        capability such as orders.cancel.
        """

        api_token = self.get_api_token(
            credentials
        )

        verified_customer_id = (
            self.get_verified_customer_id(
                input_payload
            )
        )

        order_reference = input_payload.get(
            "order_reference"
        )

        if (
            not isinstance(order_reference, str)
            or not order_reference.strip()
        ):
            raise ConnectorInputError(
                "An order number or order reference "
                "is required."
            )

        normalized_order_reference = (
            " ".join(
                order_reference.split()
            ).strip()
        )

        if (
            len(normalized_order_reference)
            > 80
        ):
            raise ConnectorInputError(
                "The order reference is too long."
            )

        allow_cancelled = (
            input_payload.get(
                "allow_cancelled"
            )
            is True
        )

        execution_url = await self.build_remote_url(
            connection=connection,
            configured_path=(
                connector_configuration.get(
                    "resolve_path"
                )
            ),
            default_path=(
                "/api/integrations/engagepilot/"
                "capabilities/orders/resolve/"
            ),
        )

        headers = {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_token}",
            "X-EngagePilot-Connection-ID": str(
                connection.id
            ),
        }

        response_payload = (
            await self.perform_json_request(
                method="POST",
                url=execution_url,
                headers=headers,
                json_payload={
                    "verified_customer_id": (
                        verified_customer_id
                    ),
                    "order_reference": (
                        normalized_order_reference
                    ),
                    "allow_cancelled": (
                        allow_cancelled
                    ),
                },
            )
        )

        remote_customer_id = (
            self.validate_remote_customer_identity(
                trusted_customer_id=(
                    verified_customer_id
                ),
                remote_customer_id=(
                    response_payload.get(
                        "verified_customer_id"
                    )
                ),
            )
        )

        if (
            response_payload.get(
                "ownership_verified"
            )
            is not True
        ):
            raise ConnectorRemoteError(
                "Django Commerce did not verify "
                "order ownership."
            )

        order = self.validate_django_order(
            response_payload
        )

        if (
            order.get(
                "is_cancelled"
            )
            is True
            and not allow_cancelled
        ):
            raise ConnectorInputError(
                "This order has already been cancelled."
            )

        output_payload = {
            **order,
            "verified_customer_id": (
                verified_customer_id
            ),
            "ownership_verified": True,
        }

        if remote_customer_id is not None:
            output_payload[
                "remote_verified_customer_id"
            ] = remote_customer_id

        message = response_payload.get(
            "message"
        )

        if not isinstance(message, str):
            message = (
                "Verified customer order resolved "
                "successfully."
            )

        return ConnectorActionResult(
            message=message,
            output_payload=output_payload,
        )

    async def cancel_order(
        self,
        *,
        connection: ConnectedSystem,
        credentials: dict[str, str],
        input_payload: dict[str, Any],
        connector_configuration: dict[str, Any],
    ) -> ConnectorActionResult:
        """Cancel one backend-verified Django Commerce order."""

        api_token = self.get_api_token(
            credentials
        )

        verified_customer_id = (
            self.get_verified_customer_id(
                input_payload
            )
        )

        if (
            input_payload.get(
                "ownership_verified"
            )
            is not True
        ):
            raise ConnectorInputError(
                "Order ownership must be verified "
                "before cancellation."
            )

        order_id = input_payload.get(
            "order_id"
        )

        if (
            not isinstance(order_id, str)
            or not order_id.strip()
        ):
            raise ConnectorInputError(
                "A trusted order_id is required."
            )

        normalized_order_id = (
            order_id.strip()
        )

        if (
            not normalized_order_id.startswith(
                "order:"
            )
        ):
            raise ConnectorInputError(
                "A valid Django Commerce order_id "
                "is required."
            )

        refund_original_payment_methods = (
            input_payload.get(
                "refund_original_payment_methods"
            )
            is True
        )

        if refund_original_payment_methods:
            raise ConnectorInputError(
                "Django Commerce automatic refund during "
                "order cancellation is not supported by "
                "this connector."
            )

        requested_restock = (
            input_payload.get(
                "restock"
            )
            is True
        )

        requested_notify_customer = (
            input_payload.get(
                "notify_customer"
            )
            is True
        )

        execution_url = await self.build_remote_url(
            connection=connection,
            configured_path=(
                connector_configuration.get(
                    "cancel_path"
                )
            ),
            default_path=(
                "/api/integrations/engagepilot/"
                "capabilities/orders/cancel/"
            ),
        )

        headers = {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_token}",
            "X-EngagePilot-Connection-ID": str(
                connection.id
            ),
        }

        response_payload = (
            await self.perform_json_request(
                method="POST",
                url=execution_url,
                headers=headers,
                json_payload={
                    "verified_customer_id": (
                        verified_customer_id
                    ),
                    "order_id": (
                        normalized_order_id
                    ),
                },
            )
        )

        remote_customer_id = (
            self.validate_remote_customer_identity(
                trusted_customer_id=(
                    verified_customer_id
                ),
                remote_customer_id=(
                    response_payload.get(
                        "verified_customer_id"
                    )
                ),
            )
        )

        if (
            response_payload.get(
                "ownership_verified"
            )
            is not True
        ):
            raise ConnectorRemoteError(
                "Django Commerce did not verify "
                "order ownership during cancellation."
            )

        order = self.validate_django_order(
            response_payload
        )

        if (
            order.get(
                "order_id"
            )
            != normalized_order_id
        ):
            raise ConnectorRemoteError(
                "Django Commerce returned a different "
                "order after cancellation."
            )

        cancellation_confirmed = (
            response_payload.get(
                "cancelled"
            )
            is True
            or order.get(
                "is_cancelled"
            )
            is True
        )

        if not cancellation_confirmed:
            raise ConnectorRemoteError(
                "Django Commerce did not confirm "
                "the order cancellation."
            )

        output_payload = {
            **order,
            "status": "cancelled",
            "verified_customer_id": (
                verified_customer_id
            ),
            "ownership_verified": True,
            "cancelled": True,
            "requested_restock": (
                requested_restock
            ),
            "requested_notify_customer": (
                requested_notify_customer
            ),
            "automatic_refund_requested": False,
        }

        if remote_customer_id is not None:
            output_payload[
                "remote_verified_customer_id"
            ] = remote_customer_id

        message = response_payload.get(
            "message"
        )

        if not isinstance(message, str):
            message = (
                "Django Commerce order cancelled "
                "successfully."
            )

        return ConnectorActionResult(
            message=message,
            output_payload=output_payload,
        )

    async def prepare_checkout(
        self,
        *,
        connection: ConnectedSystem,
        credentials: dict[str, str],
        input_payload: dict[str, Any],
        connector_configuration: dict[str, Any],
    ) -> ConnectorActionResult:
        """Prepare checkout through the Django integration API."""

        api_token = self.get_api_token(credentials)
        verified_customer_id = self.get_verified_customer_id(
            input_payload
        )
        cart_id = input_payload.get("cart_id")
        expected_lines = input_payload.get("expected_lines")

        if not isinstance(cart_id, str) or not cart_id.strip():
            raise ConnectorInputError("A valid cart_id is required.")

        if not isinstance(expected_lines, list) or not expected_lines:
            raise ConnectorInputError(
                "A trusted non-empty cart snapshot is required."
            )

        execution_url = await self.build_remote_url(
            connection=connection,
            configured_path=connector_configuration.get("prepare_path"),
            default_path=(
                "/api/integrations/engagepilot/"
                "capabilities/checkout/prepare/"
            ),
        )

        headers = {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_token}",
            "X-EngagePilot-Connection-ID": str(connection.id),
        }

        response_payload = await self.perform_json_request(
            method="POST",
            url=execution_url,
            headers=headers,
            json_payload={
                "verified_customer_id": verified_customer_id,
                "cart_id": cart_id.strip(),
                "expected_lines": expected_lines,
            },
        )

        raw_cart = response_payload.get("cart")
        normalized_cart = (
            self.normalize_django_cart(raw_cart)
            if isinstance(raw_cart, dict)
            else None
        )

        checkout_url = response_payload.get("checkout_url")

        if (
            (not isinstance(checkout_url, str) or not checkout_url.strip())
            and isinstance(normalized_cart, dict)
        ):
            checkout_url = normalized_cart.get("checkout_url")

        if not isinstance(checkout_url, str) or not checkout_url.strip():
            raise ConnectorRemoteError(
                "Django Commerce did not return a checkout URL."
            )

        safe_checkout_url = (
            self.validate_checkout_handoff_url(
                checkout_url=checkout_url,
                connection=connection,
            )
        )

        output_payload: dict[str, Any] = {
            **response_payload,
            "cart_id": cart_id.strip(),
            "checkout_url": safe_checkout_url,
            "checkout_ready": True,
            "handoff_type": "hosted_checkout",
            "payment_collected_by_agent": False,
            "order_placed_by_agent": False,
        }

        if isinstance(normalized_cart, dict):
            output_payload["cart"] = normalized_cart
            output_payload.update(normalized_cart)
            output_payload["checkout_url"] = safe_checkout_url

        message = response_payload.get("message")

        if not isinstance(message, str):
            message = (
                "Django Commerce checkout handoff "
                "prepared successfully."
            )

        return ConnectorActionResult(
            message=message,
            output_payload=output_payload,
        )

    @staticmethod
    def normalize_django_product(
        product: dict[str, Any],
    ) -> dict[str, Any]:
        """Convert a Django product into common format."""

        external_id = product.get(
            "external_id",
            product.get("id"),
        )

        title = product.get(
            "title",
            product.get("name"),
        )

        handle = product.get(
            "handle",
            product.get("slug"),
        )

        vendor = product.get(
            "vendor",
            product.get("brand"),
        )

        product_type = product.get(
            "product_type",
            product.get("category"),
        )

        image = product.get("image")

        if image is None:
            image_url = product.get(
                "image_url"
            )

            if isinstance(image_url, str):
                image = {
                    "url": image_url,
                    "alt_text": title,
                }

        price = product.get("price")

        if not isinstance(price, dict):
            minimum_price = product.get(
                "minimum_price",
                product.get("min_price"),
            )

            maximum_price = product.get(
                "maximum_price",
                product.get("max_price"),
            )

            currency = product.get(
                "currency",
                "PKR",
            )

            if minimum_price is not None:
                price = {
                    "minimum": str(minimum_price),
                    "maximum": str(
                        maximum_price
                        if maximum_price is not None
                        else minimum_price
                    ),
                    "currency": currency,
                }

            else:
                price = None

        variants = product.get(
            "variants",
            [],
        )

        if not isinstance(variants, list):
            variants = []

        return {
            "external_id": (
                str(external_id)
                if external_id is not None
                else None
            ),
            "title": title,
            "description": product.get(
                "description"
            ),
            "handle": handle,
            "vendor": vendor,
            "product_type": product_type,
            "available": product.get(
                "available",
                product.get(
                    "in_stock",
                    True,
                ),
            ),
            "url": product.get("url"),
            "image": image,
            "price": price,
            "variants": variants,
        }

    async def search_products(
        self,
        *,
        connection: ConnectedSystem,
        credentials: dict[str, str],
        input_payload: dict[str, Any],
        connector_configuration: dict[str, Any],
    ) -> ConnectorActionResult:
        """Search products through Django integration API."""

        api_token = self.get_api_token(
            credentials
        )

        query = input_payload.get("query")
        limit = input_payload.get("limit")

        if not isinstance(query, str):
            raise ConnectorInputError(
                "A valid product search query is required."
            )

        query = " ".join(
            query.split()
        )

        if len(query) > 500:
            raise ConnectorInputError(
                "The product search query is too long."
            )

        if (
            not isinstance(limit, int)
            or isinstance(limit, bool)
            or limit < 1
        ):
            raise ConnectorInputError(
                "A valid product search limit is required."
            )

        execution_url = await self.build_remote_url(
            connection=connection,
            configured_path=connector_configuration.get(
                "execution_path"
            ),
            default_path=(
                "/api/integrations/engagepilot/"
                "capabilities/products/search/"
            ),
        )

        headers = {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_token}",
            "X-EngagePilot-Connection-ID": str(
                connection.id
            ),
        }

        remote_payload = {
            **input_payload,
            "query": query,
            "limit": limit,
        }

        response_payload = await self.perform_json_request(
            method="POST",
            url=execution_url,
            headers=headers,
            json_payload=remote_payload,
        )

        raw_products = response_payload.get(
            "products"
        )

        if not isinstance(raw_products, list):
            raise ConnectorRemoteError(
                "Django Commerce response must include "
                "a products list."
            )

        products = [
            self.normalize_django_product(product)
            for product in raw_products
            if isinstance(product, dict)
        ]

        raw_total_count = response_payload.get(
            "total_count"
        )

        total_count = (
            raw_total_count
            if isinstance(raw_total_count, int)
            else len(products)
        )

        has_more = response_payload.get(
            "has_more",
            False,
        )

        if not isinstance(has_more, bool):
            has_more = False

        next_cursor = response_payload.get(
            "next_cursor"
        )

        if (
            next_cursor is not None
            and not isinstance(next_cursor, str)
        ):
            next_cursor = str(next_cursor)

        message = response_payload.get(
            "message"
        )

        if not isinstance(message, str):
            message = (
                f"Found {len(products)} product"
                f"{'' if len(products) == 1 else 's'}."
            )

        return ConnectorActionResult(
            message=message,
            output_payload={
                "query": query,
                "products": products,
                "returned_count": len(products),
                "total_count": total_count,
                "has_more": has_more,
                "next_cursor": next_cursor,
                "previous_cursor": response_payload.get(
                    "previous_cursor"
                ),
            },
        )

    @staticmethod
    def resolve_inventory_status(
        *,
        available_for_sale: bool | None,
        currently_not_in_stock: bool,
        quantity_available: int | None,
    ) -> str:
        """Convert remote inventory data into a common status."""

        if currently_not_in_stock:
            return "backorder"

        if quantity_available is not None:
            if quantity_available > 0:
                return "in_stock"

            return "out_of_stock"

        if available_for_sale is False:
            return "out_of_stock"

        return "unknown"

    async def check_inventory(
        self,
        *,
        connection: ConnectedSystem,
        credentials: dict[str, str],
        input_payload: dict[str, Any],
        connector_configuration: dict[str, Any],
    ) -> ConnectorActionResult:
        """Check inventory through the Django integration API."""

        api_token = self.get_api_token(
            credentials
        )

        item_id = input_payload.get("item_id")

        requested_quantity = input_payload.get(
            "requested_quantity"
        )

        location_id = input_payload.get(
            "location_id"
        )

        if not isinstance(item_id, str) or not item_id:
            raise ConnectorInputError(
                "A valid item_id is required."
            )

        if (
            not isinstance(requested_quantity, int)
            or isinstance(requested_quantity, bool)
            or requested_quantity < 1
        ):
            raise ConnectorInputError(
                "requested_quantity must be a positive integer."
            )

        if (
            location_id is not None
            and not isinstance(location_id, str)
        ):
            raise ConnectorInputError(
                "location_id must be a string."
            )

        execution_url = await self.build_remote_url(
            connection=connection,
            configured_path=connector_configuration.get(
                "execution_path"
            ),
            default_path=(
                "/api/integrations/engagepilot/"
                "capabilities/inventory/check/"
            ),
        )

        headers = {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_token}",
            "X-EngagePilot-Connection-ID": str(
                connection.id
            ),
        }

        remote_payload: dict[str, Any] = {
            "item_id": item_id,
            "requested_quantity": requested_quantity,
        }

        if location_id is not None:
            remote_payload["location_id"] = (
                location_id
            )

        response_payload = await self.perform_json_request(
            method="POST",
            url=execution_url,
            headers=headers,
            json_payload=remote_payload,
        )

        returned_item_id = response_payload.get(
            "item_id",
            item_id,
        )

        if str(returned_item_id) != item_id:
            raise ConnectorRemoteError(
                "Django Commerce returned inventory "
                "for a different item."
            )

        quantity_available = response_payload.get(
            "quantity_available"
        )

        if (
            quantity_available is not None
            and (
                not isinstance(quantity_available, int)
                or isinstance(quantity_available, bool)
                or quantity_available < 0
            )
        ):
            raise ConnectorRemoteError(
                "Django Commerce returned an invalid "
                "quantity_available value."
            )

        available_for_sale = response_payload.get(
            "available_for_sale"
        )

        if available_for_sale is not None and not isinstance(
            available_for_sale,
            bool,
        ):
            raise ConnectorRemoteError(
                "Django Commerce returned an invalid "
                "available_for_sale value."
            )

        if (
            available_for_sale is None
            and quantity_available is not None
        ):
            available_for_sale = (
                quantity_available > 0
            )

        currently_not_in_stock = response_payload.get(
            "currently_not_in_stock",
            False,
        )

        if not isinstance(
            currently_not_in_stock,
            bool,
        ):
            raise ConnectorRemoteError(
                "Django Commerce returned an invalid "
                "currently_not_in_stock value."
            )

        stock_status = response_payload.get(
            "stock_status"
        )

        valid_stock_statuses = {
            "in_stock",
            "out_of_stock",
            "backorder",
            "unknown",
        }

        if stock_status not in valid_stock_statuses:
            stock_status = self.resolve_inventory_status(
                available_for_sale=available_for_sale,
                currently_not_in_stock=(
                    currently_not_in_stock
                ),
                quantity_available=quantity_available,
            )

        can_fulfill = response_payload.get(
            "can_fulfill_requested_quantity"
        )

        if can_fulfill is not None and not isinstance(
            can_fulfill,
            bool,
        ):
            raise ConnectorRemoteError(
                "Django Commerce returned an invalid "
                "fulfilment result."
            )

        if (
            can_fulfill is None
            and quantity_available is not None
        ):
            can_fulfill = (
                quantity_available
                >= requested_quantity
            )

        item = response_payload.get("item")

        if item is not None and not isinstance(
            item,
            dict,
        ):
            raise ConnectorRemoteError(
                "Django Commerce returned invalid item data."
            )

        message = response_payload.get(
            "message"
        )

        if not isinstance(message, str):
            message = (
                "Inventory information retrieved successfully."
            )

        return ConnectorActionResult(
            message=message,
            output_payload={
                "item_id": item_id,
                "requested_quantity": requested_quantity,
                "quantity_available": quantity_available,
                "quantity_known": (
                    quantity_available is not None
                ),
                "available_for_sale": available_for_sale,
                "currently_not_in_stock": (
                    currently_not_in_stock
                ),
                "can_fulfill_requested_quantity": (
                    can_fulfill
                ),
                "stock_status": stock_status,
                "location_id": response_payload.get(
                    "location_id",
                    location_id,
                ),
                "item": item,
            },
        )
    async def execute_customer_action(
        self, *, connection, credentials, input_payload, connector_configuration
    ) -> ConnectorActionResult:
        """Run allowlisted authenticated Django actions under trusted identity."""
        customer_id = self.get_verified_customer_id(input_payload)
        action = input_payload.get("action")
        # Defense-in-depth: do not expose an arbitrary remote method or path.
        from app.capabilities.customer_actions import CUSTOMER_ACTION_BY_KEY
        if action not in CUSTOMER_ACTION_BY_KEY:
            raise ConnectorInputError("Unsupported customer action.")
        args = input_payload.get("arguments")
        if not isinstance(args, dict):
            raise ConnectorInputError("Customer arguments must be an object.")
        path = connector_configuration.get("action_path")
        url = await self.build_remote_url(
            connection=connection,
            configured_path=path,
            default_path="/api/integrations/engagepilot/capabilities/customer/action/",
        )
        body = await self.perform_json_request(
            method="POST", url=url,
            headers={
                "Accept": "application/json",
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.get_api_token(credentials)}",
                "X-EngagePilot-Connection-ID": str(connection.id),
            },
            json_payload={
                "verified_customer_id": customer_id,
                "action": action,
                "arguments": args,
            },
        )
        return ConnectorActionResult(
            message=str(body.get("message") or "Customer action completed."),
            output_payload={"customer_action": action, **body},
        )

