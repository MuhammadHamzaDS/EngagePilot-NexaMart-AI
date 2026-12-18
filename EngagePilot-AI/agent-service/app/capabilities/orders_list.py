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


class OrdersListHandler(BaseCapabilityHandler):
    """
    Universal handler for verified-customer order reads.

    The same read capability supports:
    - recent-order listing,
    - live status/tracking reads,
    - cancellation discovery.

    Customer identity always comes from trusted backend context.
    """

    implementation_key = "commerce.orders.list"

    _ALLOWED_PURPOSES = {
        "list",
        "status",
        "cancellation",
    }

    @staticmethod
    def _normalize_text(
        value: Any,
    ) -> str | None:
        """Normalize optional human-readable text."""

        if not isinstance(
            value,
            str,
        ):
            return None

        normalized_value = " ".join(
            value.split()
        ).strip()

        return normalized_value or None

    @staticmethod
    def _resolve_boolean_setting(
        *,
        policy_settings: dict[str, Any],
        connector_configuration: dict[str, Any],
        policy_key: str,
        connector_key: str,
        default: bool,
    ) -> bool:
        """Resolve a boolean setting from policy or connector config."""

        policy_value = policy_settings.get(
            policy_key
        )

        if isinstance(
            policy_value,
            bool,
        ):
            return policy_value

        connector_value = (
            connector_configuration.get(
                connector_key
            )
        )

        if isinstance(
            connector_value,
            bool,
        ):
            return connector_value

        return default

    @staticmethod
    def _resolve_integer_setting(
        *,
        input_payload: dict[str, Any],
        policy_settings: dict[str, Any],
        connector_configuration: dict[str, Any],
        input_key: str,
        policy_key: str,
        connector_key: str,
        default: int,
        minimum: int,
        maximum: int,
    ) -> int:
        """Resolve and clamp an integer configuration value."""

        candidate_values = [
            input_payload.get(
                input_key
            ),
            policy_settings.get(
                policy_key
            ),
            connector_configuration.get(
                connector_key
            ),
        ]

        for value in candidate_values:
            if (
                isinstance(value, int)
                and not isinstance(
                    value,
                    bool,
                )
            ):
                return max(
                    minimum,
                    min(
                        maximum,
                        value,
                    ),
                )

        return default

    @classmethod
    def validate_input(
        cls,
        input_payload: dict[str, Any],
        policy_settings: dict[str, Any],
        connector_configuration: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Validate trusted customer order-read input.

        Customer identity must come from trusted backend context,
        not from the language model or customer message metadata.
        """

        require_verified_customer = (
            cls._resolve_boolean_setting(
                policy_settings=policy_settings,
                connector_configuration=connector_configuration,
                policy_key="require_verified_customer",
                connector_key="require_verified_customer",
                default=True,
            )
        )

        if not require_verified_customer:
            raise CapabilityHandlerInputError(
                "Customer verification must be enabled "
                "for orders.list."
            )

        requester_type = input_payload.get(
            "requester_type"
        )

        if requester_type != "customer":
            raise CapabilityHandlerInputError(
                "orders.list requires a verified "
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
                "before orders can be read."
            )

        raw_purpose = cls._normalize_text(
            input_payload.get(
                "purpose"
            )
        )

        purpose = (
            raw_purpose.casefold()
            if raw_purpose is not None
            else "list"
        )

        if purpose not in cls._ALLOWED_PURPOSES:
            raise CapabilityHandlerInputError(
                "orders.list purpose must be one of: "
                "list, status, cancellation."
            )

        order_reference = cls._normalize_text(
            input_payload.get(
                "order_reference"
            )
        )

        if (
            order_reference is not None
            and len(order_reference) > 80
        ):
            raise CapabilityHandlerInputError(
                "The order reference is too long."
            )

        if purpose != "status":
            order_reference = None

        include_cancelled = (
            cls._resolve_boolean_setting(
                policy_settings=policy_settings,
                connector_configuration=connector_configuration,
                policy_key="include_cancelled",
                connector_key="include_cancelled",
                default=False,
            )
        )

        limit = (
            cls._resolve_integer_setting(
                input_payload=input_payload,
                policy_settings=policy_settings,
                connector_configuration=connector_configuration,
                input_key="limit",
                policy_key="default_limit",
                connector_key="default_limit",
                default=10,
                minimum=1,
                maximum=25,
            )
        )

        return {
            "requester_type": "customer",
            "verified_customer_id": (
                verified_customer_id.strip()
            ),
            "include_cancelled": include_cancelled,
            "limit": limit,
            "purpose": purpose,
            "order_reference": order_reference,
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
        """Read recent orders or one exact verified-customer order."""

        normalized_payload = self.validate_input(
            input_payload,
            policy_settings,
            connector_configuration,
        )

        purpose = normalized_payload[
            "purpose"
        ]

        order_reference = normalized_payload[
            "order_reference"
        ]

        try:
            if (
                purpose == "status"
                and order_reference is not None
            ):
                connector_result = (
                    await connector_adapter.resolve_customer_order(
                        connection=connection,
                        credentials=credentials,
                        input_payload={
                            "order_reference": order_reference,
                            "verified_customer_id": (
                                normalized_payload[
                                    "verified_customer_id"
                                ]
                            ),
                            "allow_cancelled": True,
                        },
                        connector_configuration=(
                            connector_configuration
                        ),
                    )
                )

                resolved_order = dict(
                    connector_result.output_payload
                    or {}
                )

                output_payload = {
                    "orders": [
                        resolved_order
                    ],
                    "count": 1,
                    "include_cancelled": True,
                    "exact_match": True,
                }

                result_message = (
                    "Customer order status retrieved successfully."
                )

            else:
                connector_result = (
                    await connector_adapter.list_orders(
                        connection=connection,
                        credentials=credentials,
                        input_payload=normalized_payload,
                        connector_configuration=(
                            connector_configuration
                        ),
                    )
                )

                output_payload = dict(
                    connector_result.output_payload
                    or {}
                )

                output_payload[
                    "exact_match"
                ] = False

                result_message = (
                    connector_result.message
                )

        except ConnectorInputError as exc:
            raise CapabilityHandlerInputError(
                str(exc)
            ) from exc

        except ConnectorAdapterError as exc:
            raise CapabilityHandlerRemoteError(
                str(exc)
            ) from exc

        output_payload[
            "purpose"
        ] = purpose

        output_payload[
            "order_reference"
        ] = order_reference

        return CapabilityHandlerResult(
            message=result_message,
            output_payload={
                "connector_key": (
                    connector_adapter.key
                ),
                **output_payload,
            },
        )
