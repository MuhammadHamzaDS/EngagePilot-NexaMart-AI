from typing import Any

from app.capabilities.base import (
    BaseCapabilityHandler,
    CapabilityHandlerResult,
)
from app.capabilities.exceptions import (
    CapabilityHandlerInputError,
    CapabilityHandlerRemoteError,
)
from app.connectors.base import BaseConnectorAdapter
from app.connectors.exceptions import (
    ConnectorAdapterError,
    ConnectorInputError,
)
from app.models.connected_system import ConnectedSystem


class CartGetHandler(BaseCapabilityHandler):
    """Universal cart.get capability handler."""

    implementation_key = "commerce.cart.get"

    @staticmethod
    def validate_input(
        input_payload: dict[str, Any],
        policy_settings: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Validate a trusted customer cart-read request.

        Customer identity is resolved before this handler runs.
        The handler preserves that trusted identity when forwarding
        the request to the selected connector.
        """

        del policy_settings

        cart_id = input_payload.get(
            "cart_id"
        )

        if (
            not isinstance(cart_id, str)
            or not cart_id.strip()
        ):
            raise CapabilityHandlerInputError(
                "A valid cart_id is required."
            )

        requester_type = input_payload.get(
            "requester_type"
        )

        if requester_type != "customer":
            raise CapabilityHandlerInputError(
                "cart.get requires a verified "
                "customer requester."
            )

        verified_customer_id = (
            input_payload.get(
                "verified_customer_id"
            )
        )

        if (
            not isinstance(
                verified_customer_id,
                str,
            )
            or not verified_customer_id.strip()
        ):
            raise CapabilityHandlerInputError(
                "A verified customer identity is required "
                "before the cart can be read."
            )

        identity_source = input_payload.get(
            "identity_source"
        )

        if identity_source != "verified_backend_requester":
            raise CapabilityHandlerInputError(
                "cart.get requires trusted backend "
                "customer identity."
            )

        return {
            "cart_id": cart_id.strip(),
            "requester_type": "customer",
            "verified_customer_id": (
                verified_customer_id.strip()
            ),
            "identity_source": (
                "verified_backend_requester"
            ),
        }

    async def execute(
        self,
        *,
        connector_adapter: BaseConnectorAdapter,
        connection: ConnectedSystem,
        credentials: dict[str, str],
        input_payload: dict[str, Any],
        policy_settings: dict[str, Any],
        connector_configuration: dict[str, Any],
    ) -> CapabilityHandlerResult:
        """Read a cart through the selected connector."""

        normalized_payload = self.validate_input(
            input_payload,
            policy_settings,
        )

        try:
            connector_result = (
                await connector_adapter.get_cart(
                    connection=connection,
                    credentials=credentials,
                    input_payload=normalized_payload,
                    connector_configuration=(
                        connector_configuration
                    ),
                )
            )

        except ConnectorInputError as exc:
            raise CapabilityHandlerInputError(
                str(exc)
            ) from exc

        except ConnectorAdapterError as exc:
            raise CapabilityHandlerRemoteError(
                str(exc)
            ) from exc

        return CapabilityHandlerResult(
            message=connector_result.message,
            output_payload={
                "connector_key": connector_adapter.key,
                **connector_result.output_payload,
            },
        )