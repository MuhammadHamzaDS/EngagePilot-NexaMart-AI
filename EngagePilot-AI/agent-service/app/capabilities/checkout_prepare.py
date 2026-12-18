from __future__ import annotations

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
            "Trusted checkout customer context is invalid."
        )

    if (
        not isinstance(
            verified_customer_id,
            str,
        )
        or not verified_customer_id.strip()
    ):
        raise CapabilityHandlerInputError(
            "Trusted checkout customer identity is incomplete."
        )

    if identity_source != "verified_backend_requester":
        raise CapabilityHandlerInputError(
            "Trusted checkout customer identity source is invalid."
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


class CheckoutPrepareHandler(BaseCapabilityHandler):
    """Universal checkout.prepare hosted-checkout handoff handler."""

    implementation_key = "commerce.checkout.prepare"

    @staticmethod
    def validate_input(
        input_payload: dict[str, Any],
        policy_settings: dict[str, Any],
        connector_configuration: dict[str, Any],
    ) -> dict[str, Any]:
        """Validate a backend-resolved checkout cart snapshot."""

        del policy_settings
        del connector_configuration

        cart_id = input_payload.get("cart_id")
        expected_lines = input_payload.get("expected_lines")

        if not isinstance(cart_id, str) or not cart_id.strip():
            raise CapabilityHandlerInputError(
                "A trusted cart_id is required for checkout."
            )

        if not isinstance(expected_lines, list):
            raise CapabilityHandlerInputError(
                "A trusted cart snapshot is required for checkout."
            )

        if not expected_lines:
            raise CapabilityHandlerInputError(
                "The cart is empty."
            )

        if len(expected_lines) > 250:
            raise CapabilityHandlerInputError(
                "This cart has too many lines to prepare "
                "checkout safely."
            )

        normalized_lines: list[dict[str, Any]] = []
        seen_line_ids: set[str] = set()

        for raw_line in expected_lines:
            if not isinstance(raw_line, dict):
                raise CapabilityHandlerInputError(
                    "The trusted cart snapshot is invalid."
                )

            line_id = raw_line.get("line_id")
            quantity = raw_line.get("quantity")

            if (
                not isinstance(line_id, str)
                or not line_id.strip()
                or not isinstance(quantity, int)
                or isinstance(quantity, bool)
                or quantity < 1
            ):
                raise CapabilityHandlerInputError(
                    "The trusted cart snapshot contains "
                    "an invalid line."
                )

            normalized_line_id = line_id.strip()

            if normalized_line_id in seen_line_ids:
                raise CapabilityHandlerInputError(
                    "The trusted cart snapshot contains "
                    "duplicate lines."
                )

            seen_line_ids.add(
                normalized_line_id
            )

            normalized_lines.append(
                {
                    "line_id": normalized_line_id,
                    "quantity": quantity,
                }
            )

        normalized_payload: dict[str, Any] = {
            "cart_id": cart_id.strip(),
            "expected_lines": normalized_lines,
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
        """Prepare a hosted checkout through the selected connector."""

        normalized_payload = self.validate_input(
            input_payload,
            policy_settings,
            connector_configuration,
        )

        try:
            connector_result = (
                await connector_adapter.prepare_checkout(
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