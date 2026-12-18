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


class InventoryCheckHandler(BaseCapabilityHandler):
    """Universal inventory.check capability handler."""

    implementation_key = "commerce.inventory.check"

    @staticmethod
    def resolve_maximum_requested_quantity(
        policy_settings: dict[str, Any],
    ) -> int:
        """Return the configured maximum quantity for inventory checks."""

        configured_maximum = policy_settings.get(
            "maximum_requested_quantity",
            1000,
        )

        if (
            not isinstance(configured_maximum, int)
            or isinstance(configured_maximum, bool)
            or configured_maximum < 1
        ):
            return 1000

        return min(
            configured_maximum,
            10000,
        )

    @classmethod
    def validate_input(
        cls,
        input_payload: dict[str, Any],
        policy_settings: dict[str, Any],
    ) -> dict[str, Any]:
        """Validate and normalize universal inventory input."""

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

        requested_quantity = input_payload.get(
            "requested_quantity",
            1,
        )

        if (
            not isinstance(requested_quantity, int)
            or isinstance(requested_quantity, bool)
            or requested_quantity < 1
        ):
            raise CapabilityHandlerInputError(
                "requested_quantity must be a positive integer."
            )

        maximum_requested_quantity = (
            cls.resolve_maximum_requested_quantity(
                policy_settings
            )
        )

        if requested_quantity > maximum_requested_quantity:
            raise CapabilityHandlerInputError(
                "requested_quantity exceeds the configured "
                f"maximum of {maximum_requested_quantity}."
            )

        normalized_payload: dict[str, Any] = {
            "item_id": normalized_item_id,
            "requested_quantity": requested_quantity,
        }

        location_id = input_payload.get("location_id")

        if location_id is not None:
            if (
                not isinstance(location_id, str)
                or not location_id.strip()
            ):
                raise CapabilityHandlerInputError(
                    "location_id must be a valid string."
                )

            normalized_location_id = location_id.strip()

            if len(normalized_location_id) > 500:
                raise CapabilityHandlerInputError(
                    "location_id cannot exceed 500 characters."
                )

            normalized_payload["location_id"] = (
                normalized_location_id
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
        """Check inventory through the selected connector."""

        normalized_payload = self.validate_input(
            input_payload,
            policy_settings,
        )

        try:
            connector_result = (
                await connector_adapter.check_inventory(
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