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


class OrdersCancelHandler(BaseCapabilityHandler):
    """
    Universal verified-customer order cancellation handler.

    The order is resolved before confirmation by trusted backend
    argument resolution. This handler preserves that trusted order
    identity and ownership proof when forwarding to the connector.
    """

    implementation_key = "commerce.orders.cancel"

    @staticmethod
    def _normalize_text(
        value: Any,
        *,
        maximum_length: int | None = None,
    ) -> str | None:
        """Normalize optional text."""

        if value is None:
            return None

        if not isinstance(value, str):
            raise CapabilityHandlerInputError(
                "Text values must be valid strings."
            )

        normalized_value = " ".join(value.split()).strip()

        if not normalized_value:
            return None

        if (
            maximum_length is not None
            and len(normalized_value) > maximum_length
        ):
            raise CapabilityHandlerInputError(
                f"Text value cannot exceed {maximum_length} characters."
            )

        return normalized_value

    @staticmethod
    def _resolve_boolean_setting(
        *,
        input_payload: dict[str, Any],
        policy_settings: dict[str, Any],
        connector_configuration: dict[str, Any],
        input_key: str,
        policy_key: str,
        connector_key: str,
        default: bool,
    ) -> bool:
        """Resolve a boolean from input, policy, connector config, or default."""

        input_value = input_payload.get(input_key)
        if isinstance(input_value, bool):
            return input_value

        policy_value = policy_settings.get(policy_key)
        if isinstance(policy_value, bool):
            return policy_value

        connector_value = connector_configuration.get(connector_key)
        if isinstance(connector_value, bool):
            return connector_value

        return default

    @classmethod
    def validate_input(
        cls,
        input_payload: dict[str, Any],
        policy_settings: dict[str, Any],
        connector_configuration: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Validate a backend-resolved customer order cancellation request.

        Customer identity and order ownership must already be verified.
        """

        requester_type = input_payload.get("requester_type")

        if requester_type != "customer":
            raise CapabilityHandlerInputError(
                "orders.cancel requires a verified customer requester."
            )

        verified_customer_id = input_payload.get("verified_customer_id")

        if (
            not isinstance(verified_customer_id, str)
            or not verified_customer_id.strip()
        ):
            raise CapabilityHandlerInputError(
                "A verified customer identity is required "
                "before an order can be cancelled."
            )

        if input_payload.get("ownership_verified") is not True:
            raise CapabilityHandlerInputError(
                "Order ownership must be verified before cancellation."
            )

        order_id = input_payload.get("order_id")

        if (
            not isinstance(order_id, str)
            or not order_id.strip()
        ):
            raise CapabilityHandlerInputError(
                "A trusted order_id is required before cancellation."
            )

        normalized_order_id = order_id.strip()

        if len(normalized_order_id) > 500:
            raise CapabilityHandlerInputError(
                "The trusted order_id is too long."
            )

        identity_source = input_payload.get("identity_source")

        if (
            identity_source is not None
            and identity_source != "verified_backend_requester"
        ):
            raise CapabilityHandlerInputError(
                "The customer identity source is not trusted."
            )

        order_reference = cls._normalize_text(
            input_payload.get("order_reference"),
            maximum_length=80,
        )

        resolved_order_name = cls._normalize_text(
            input_payload.get("resolved_order_name"),
            maximum_length=120,
        )

        restock = cls._resolve_boolean_setting(
            input_payload=input_payload,
            policy_settings=policy_settings,
            connector_configuration=connector_configuration,
            input_key="restock",
            policy_key="default_restock",
            connector_key="default_restock",
            default=True,
        )

        notify_customer = cls._resolve_boolean_setting(
            input_payload=input_payload,
            policy_settings=policy_settings,
            connector_configuration=connector_configuration,
            input_key="notify_customer",
            policy_key="default_notify_customer",
            connector_key="default_notify_customer",
            default=True,
        )

        allow_automatic_refund = cls._resolve_boolean_setting(
            input_payload={},
            policy_settings=policy_settings,
            connector_configuration=connector_configuration,
            input_key="allow_automatic_refund",
            policy_key="allow_automatic_refund",
            connector_key="allow_automatic_refund",
            default=False,
        )

        refund_requested = (
            input_payload.get("refund_original_payment_methods")
            is True
        )

        if refund_requested and not allow_automatic_refund:
            raise CapabilityHandlerInputError(
                "Automatic refund during order cancellation "
                "is not enabled for this connection."
            )

        staff_note = cls._normalize_text(
            input_payload.get("staff_note"),
            maximum_length=255,
        )

        normalized_payload: dict[str, Any] = {
            "order_id": normalized_order_id,
            "requester_type": "customer",
            "verified_customer_id": verified_customer_id.strip(),
            "ownership_verified": True,
            "restock": restock,
            "notify_customer": notify_customer,
            "refund_original_payment_methods": (
                refund_requested and allow_automatic_refund
            ),
        }

        if identity_source is not None:
            normalized_payload["identity_source"] = (
                "verified_backend_requester"
            )

        if order_reference is not None:
            normalized_payload["order_reference"] = order_reference

        if resolved_order_name is not None:
            normalized_payload["resolved_order_name"] = resolved_order_name

        if staff_note is not None:
            normalized_payload["staff_note"] = staff_note

        trusted_optional_fields = (
            "resolution_source",
            "resolved_currency",
            "resolved_created_at",
            "resolved_total_amount",
            "resolved_financial_status",
            "resolved_fulfillment_status",
            "resolved_items",
        )

        for field_name in trusted_optional_fields:
            if field_name in input_payload:
                normalized_payload[field_name] = input_payload[field_name]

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
        """Cancel one trusted customer-owned order."""

        normalized_payload = self.validate_input(
            input_payload,
            policy_settings,
            connector_configuration,
        )

        try:
            connector_result = await connector_adapter.cancel_order(
                connection=connection,
                credentials=credentials,
                input_payload=normalized_payload,
                connector_configuration=connector_configuration,
            )

        except ConnectorInputError as exc:
            raise CapabilityHandlerInputError(str(exc)) from exc

        except ConnectorAdapterError as exc:
            raise CapabilityHandlerRemoteError(str(exc)) from exc

        return CapabilityHandlerResult(
            message=connector_result.message,
            output_payload={
                "connector_key": connector_adapter.key,
                **connector_result.output_payload,
            },
        )