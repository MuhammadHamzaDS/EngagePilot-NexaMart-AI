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


class InventoryUpdateHandler(BaseCapabilityHandler):
    """Universal inventory.update capability handler."""

    implementation_key = "commerce.inventory.update"

    @staticmethod
    def resolve_maximum_quantity(
        policy_settings: dict[str, Any],
    ) -> int:
        """Return the maximum allowed absolute inventory quantity."""

        configured_maximum = policy_settings.get(
            "maximum_quantity",
            1_000_000,
        )

        if (
            not isinstance(configured_maximum, int)
            or isinstance(configured_maximum, bool)
            or configured_maximum < 0
        ):
            return 1_000_000

        return min(
            configured_maximum,
            10_000_000,
        )

    @classmethod
    def validate_input(
        cls,
        input_payload: dict[str, Any],
        policy_settings: dict[str, Any],
    ) -> dict[str, Any]:
        """Validate and normalize universal inventory-update input."""

        item_id = input_payload.get("item_id")

        if (
            not isinstance(item_id, str)
            or not item_id.strip()
        ):
            raise CapabilityHandlerInputError(
                "A valid item_id is required."
            )

        normalized_item_id = item_id.strip()

        if len(normalized_item_id) > 500:
            raise CapabilityHandlerInputError(
                "item_id cannot exceed 500 characters."
            )

        quantity = input_payload.get("quantity")

        if (
            not isinstance(quantity, int)
            or isinstance(quantity, bool)
            or quantity < 0
        ):
            raise CapabilityHandlerInputError(
                "quantity must be a whole number greater "
                "than or equal to zero."
            )

        maximum_quantity = cls.resolve_maximum_quantity(
            policy_settings
        )

        if quantity > maximum_quantity:
            raise CapabilityHandlerInputError(
                "quantity exceeds the configured maximum "
                f"of {maximum_quantity}."
            )

        normalized_payload: dict[str, Any] = {
            "item_id": normalized_item_id,
            "quantity": quantity,
        }

        location_id = input_payload.get(
            "location_id"
        )

        if location_id is not None:
            if (
                not isinstance(location_id, str)
                or not location_id.strip()
            ):
                raise CapabilityHandlerInputError(
                    "location_id must be a valid string."
                )

            normalized_location_id = (
                location_id.strip()
            )

            if len(normalized_location_id) > 500:
                raise CapabilityHandlerInputError(
                    "location_id cannot exceed 500 characters."
                )

            normalized_payload["location_id"] = (
                normalized_location_id
            )

        idempotency_key = input_payload.get(
            "idempotency_key"
        )

        if idempotency_key is not None:
            if (
                not isinstance(idempotency_key, str)
                or not idempotency_key.strip()
            ):
                raise CapabilityHandlerInputError(
                    "idempotency_key must be a valid string."
                )

            normalized_idempotency_key = (
                idempotency_key.strip()
            )

            if len(normalized_idempotency_key) > 255:
                raise CapabilityHandlerInputError(
                    "idempotency_key cannot exceed 255 characters."
                )

            normalized_payload["idempotency_key"] = (
                normalized_idempotency_key
            )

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
        """Execute inventory.update through the selected connector."""

        normalized_payload = self.validate_input(
            input_payload,
            policy_settings,
        )

        try:
            connector_result = (
                await connector_adapter.update_inventory(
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