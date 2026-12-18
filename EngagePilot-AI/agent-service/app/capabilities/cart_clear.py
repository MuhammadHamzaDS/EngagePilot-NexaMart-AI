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


class CartClearHandler(BaseCapabilityHandler):
    """Universal cart.clear capability handler."""

    implementation_key = "commerce.cart.clear"

    @staticmethod
    def validate_input(
        input_payload: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Validate a trusted cart-clear snapshot.

        expected_line_ids are resolved before confirmation. The
        connector rechecks the live cart at execution time so a cart
        changed after confirmation is never cleared silently.
        """

        cart_id = input_payload.get("cart_id")

        if (
            not isinstance(cart_id, str)
            or not cart_id.strip()
        ):
            raise CapabilityHandlerInputError(
                "A valid cart_id is required."
            )

        expected_line_ids = input_payload.get(
            "expected_line_ids"
        )

        if not isinstance(expected_line_ids, list):
            raise CapabilityHandlerInputError(
                "A trusted cart snapshot is required."
            )

        normalized_line_ids: list[str] = []

        for line_id in expected_line_ids:
            if (
                not isinstance(line_id, str)
                or not line_id.strip()
            ):
                raise CapabilityHandlerInputError(
                    "The trusted cart snapshot contains "
                    "an invalid line ID."
                )

            normalized_line_ids.append(
                line_id.strip()
            )

        normalized_payload: dict[str, Any] = {
            "cart_id": cart_id.strip(),
            "expected_line_ids": normalized_line_ids,
            "resolved_items": input_payload.get(
                "resolved_items",
                [],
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
        """Clear a confirmed cart through the selected connector."""

        del policy_settings

        normalized_payload = self.validate_input(
            input_payload
        )

        try:
            connector_result = (
                await connector_adapter.clear_cart(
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