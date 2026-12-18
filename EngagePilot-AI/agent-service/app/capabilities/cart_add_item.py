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
)
from app.models.connected_system import ConnectedSystem


class CartAddItemHandler(BaseCapabilityHandler):
    """Universal cart.add_item capability handler."""

    implementation_key = "commerce.cart.add_item"

    @staticmethod
    def validate_input(
        input_payload: dict[str, Any],
        policy_settings: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Validate and normalize universal cart input.

        Trusted customer identity is resolved before this handler runs.
        The handler preserves that trusted identity when forwarding the
        request to the selected connector.
        """

        cart_id = input_payload.get("cart_id")
        item_id = input_payload.get("item_id")
        quantity = input_payload.get(
            "quantity",
            1,
        )

        if cart_id is not None and (
            not isinstance(cart_id, str)
            or not cart_id.strip()
        ):
            raise CapabilityHandlerInputError(
                "cart_id must be a valid string when provided."
            )

        if (
            not isinstance(item_id, str)
            or not item_id.strip()
        ):
            raise CapabilityHandlerInputError(
                "A valid item_id is required."
            )

        if (
            not isinstance(quantity, int)
            or isinstance(quantity, bool)
            or quantity < 1
        ):
            raise CapabilityHandlerInputError(
                "Quantity must be a positive integer."
            )

        maximum_quantity = policy_settings.get(
            "maximum_quantity",
            20,
        )

        if (
            not isinstance(maximum_quantity, int)
            or isinstance(maximum_quantity, bool)
            or maximum_quantity < 1
        ):
            maximum_quantity = 20

        if quantity > maximum_quantity:
            raise CapabilityHandlerInputError(
                "Requested quantity exceeds the configured "
                f"maximum of {maximum_quantity}."
            )

        requester_type = input_payload.get(
            "requester_type"
        )

        if requester_type != "customer":
            raise CapabilityHandlerInputError(
                "cart.add_item requires a verified "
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
                "before an item can be added to the cart."
            )

        identity_source = input_payload.get(
            "identity_source"
        )

        if identity_source != "verified_backend_requester":
            raise CapabilityHandlerInputError(
                "cart.add_item requires trusted backend "
                "customer identity."
            )

        normalized_payload: dict[str, Any] = {
            "cart_id": (
                cart_id.strip()
                if isinstance(cart_id, str)
                else None
            ),
            "item_id": item_id.strip(),
            "quantity": quantity,
            "requester_type": "customer",
            "verified_customer_id": (
                verified_customer_id.strip()
            ),
            "identity_source": (
                "verified_backend_requester"
            ),
        }

        return normalized_payload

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
        """Execute cart.add_item through the selected connector."""

        normalized_payload = self.validate_input(
            input_payload,
            policy_settings,
        )

        try:
            connector_result = (
                await connector_adapter.add_cart_item(
                    connection=connection,
                    credentials=credentials,
                    input_payload=normalized_payload,
                    connector_configuration=(
                        connector_configuration
                    ),
                )
            )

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