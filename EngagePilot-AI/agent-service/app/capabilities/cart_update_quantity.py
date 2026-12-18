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


def preserve_trusted_customer_context(
    *,
    input_payload: dict[str, Any],
    normalized_payload: dict[str, Any],
) -> dict[str, Any]:
    """
    Preserve trusted backend customer identity when it is available.

    The universal capability remains connector-neutral:
    connectors that do not require verified customer identity can run
    without these fields, while connectors such as Django Commerce can
    consume the trusted identity resolved earlier in the request flow.
    """

    requester_type = input_payload.get(
        "requester_type"
    )
    verified_customer_id = input_payload.get(
        "verified_customer_id"
    )
    identity_source = input_payload.get(
        "identity_source"
    )

    identity_context_present = any(
        value is not None
        for value in (
            requester_type,
            verified_customer_id,
            identity_source,
        )
    )

    if not identity_context_present:
        return normalized_payload

    if requester_type != "customer":
        raise CapabilityHandlerInputError(
            "Trusted cart customer context is invalid."
        )

    if (
        not isinstance(
            verified_customer_id,
            str,
        )
        or not verified_customer_id.strip()
    ):
        raise CapabilityHandlerInputError(
            "Trusted cart customer identity is incomplete."
        )

    if identity_source != "verified_backend_requester":
        raise CapabilityHandlerInputError(
            "Trusted cart customer identity source is invalid."
        )

    normalized_payload.update(
        {
            "requester_type": "customer",
            "verified_customer_id": (
                verified_customer_id.strip()
            ),
            "identity_source": (
                "verified_backend_requester"
            ),
        }
    )

    return normalized_payload


class CartUpdateQuantityHandler(BaseCapabilityHandler):
    """Universal cart.update_quantity capability handler."""

    implementation_key = "commerce.cart.update_quantity"

    @staticmethod
    def validate_input(
        input_payload: dict[str, Any],
        policy_settings: dict[str, Any],
    ) -> dict[str, Any]:
        """Validate trusted cart-line quantity input."""

        cart_id = input_payload.get("cart_id")
        line_id = input_payload.get("line_id")
        quantity = input_payload.get("quantity")

        if (
            not isinstance(cart_id, str)
            or not cart_id.strip()
        ):
            raise CapabilityHandlerInputError(
                "A valid cart_id is required."
            )

        if (
            not isinstance(line_id, str)
            or not line_id.strip()
        ):
            raise CapabilityHandlerInputError(
                "A trusted cart line_id is required."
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

        normalized_payload: dict[str, Any] = {
            "cart_id": cart_id.strip(),
            "line_id": line_id.strip(),
            "quantity": quantity,
            "resolved_item": input_payload.get(
                "resolved_item"
            ),
        }

        return preserve_trusted_customer_context(
            input_payload=input_payload,
            normalized_payload=normalized_payload,
        )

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
        """Update one resolved cart line through the connector."""

        normalized_payload = self.validate_input(
            input_payload,
            policy_settings,
        )

        try:
            connector_result = (
                await connector_adapter.update_cart_item_quantity(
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