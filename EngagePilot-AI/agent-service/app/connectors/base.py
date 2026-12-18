from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from app.connectors.exceptions import (
    ConnectorCapabilityNotSupportedError,
)

if TYPE_CHECKING:
    from app.models.connected_system import (
        ConnectedSystem,
    )


@dataclass(
    frozen=True,
    slots=True,
)
class ConnectorVerificationResult:
    """Normalized connector verification result."""

    external_identifier: str | None
    display_name: str | None
    message: str

    metadata: dict[str, Any] = field(
        default_factory=dict,
    )


@dataclass(
    frozen=True,
    slots=True,
)
class ConnectorActionResult:
    """Normalized result returned by connector actions."""

    message: str

    output_payload: dict[str, Any] = field(
        default_factory=dict,
    )


class BaseConnectorAdapter(ABC):
    """Base interface implemented by connector adapters."""

    key: str

    @abstractmethod
    async def verify(
        self,
        *,
        connection: ConnectedSystem,
        credentials: dict[str, str],
    ) -> ConnectorVerificationResult:
        """Verify credentials and remote-system connectivity."""

    async def add_cart_item(
        self,
        *,
        connection: ConnectedSystem,
        credentials: dict[str, str],
        input_payload: dict[str, Any],
        connector_configuration: dict[str, Any],
    ) -> ConnectorActionResult:
        """Add an item to a remote commerce cart."""

        del connection
        del credentials
        del input_payload
        del connector_configuration

        raise ConnectorCapabilityNotSupportedError(
            f"Connector '{self.key}' does not support "
            "the cart.add_item capability."
        )

    async def get_cart(
        self,
        *,
        connection: ConnectedSystem,
        credentials: dict[str, str],
        input_payload: dict[str, Any],
        connector_configuration: dict[str, Any],
    ) -> ConnectorActionResult:
        """Read a remote commerce cart."""

        del connection
        del credentials
        del input_payload
        del connector_configuration

        raise ConnectorCapabilityNotSupportedError(
            f"Connector '{self.key}' does not support "
            "the cart.get capability."
        )

    async def remove_cart_item(
        self,
        *,
        connection: ConnectedSystem,
        credentials: dict[str, str],
        input_payload: dict[str, Any],
        connector_configuration: dict[str, Any],
    ) -> ConnectorActionResult:
        """Remove one trusted line from a remote commerce cart."""

        del connection
        del credentials
        del input_payload
        del connector_configuration

        raise ConnectorCapabilityNotSupportedError(
            f"Connector '{self.key}' does not support "
            "the cart.remove_item capability."
        )

    async def update_cart_item_quantity(
        self,
        *,
        connection: ConnectedSystem,
        credentials: dict[str, str],
        input_payload: dict[str, Any],
        connector_configuration: dict[str, Any],
    ) -> ConnectorActionResult:
        """Update one trusted cart-line quantity."""

        del connection
        del credentials
        del input_payload
        del connector_configuration

        raise ConnectorCapabilityNotSupportedError(
            f"Connector '{self.key}' does not support "
            "the cart.update_quantity capability."
        )

    async def clear_cart(
        self,
        *,
        connection: ConnectedSystem,
        credentials: dict[str, str],
        input_payload: dict[str, Any],
        connector_configuration: dict[str, Any],
    ) -> ConnectorActionResult:
        """Clear a confirmed remote commerce cart."""

        del connection
        del credentials
        del input_payload
        del connector_configuration

        raise ConnectorCapabilityNotSupportedError(
            f"Connector '{self.key}' does not support "
            "the cart.clear capability."
        )

    async def prepare_checkout(
        self,
        *,
        connection: ConnectedSystem,
        credentials: dict[str, str],
        input_payload: dict[str, Any],
        connector_configuration: dict[str, Any],
    ) -> ConnectorActionResult:
        """Prepare a secure handoff to the commerce platform checkout."""

        del connection
        del credentials
        del input_payload
        del connector_configuration

        raise ConnectorCapabilityNotSupportedError(
            f"Connector '{self.key}' does not support "
            "the checkout.prepare capability."
        )

    async def search_products(
        self,
        *,
        connection: ConnectedSystem,
        credentials: dict[str, str],
        input_payload: dict[str, Any],
        connector_configuration: dict[str, Any],
    ) -> ConnectorActionResult:
        """Search products in a remote commerce system."""

        del connection
        del credentials
        del input_payload
        del connector_configuration

        raise ConnectorCapabilityNotSupportedError(
            f"Connector '{self.key}' does not support "
            "the products.search capability."
        )

    async def check_inventory(
        self,
        *,
        connection: ConnectedSystem,
        credentials: dict[str, str],
        input_payload: dict[str, Any],
        connector_configuration: dict[str, Any],
    ) -> ConnectorActionResult:
        """Check inventory in a remote commerce system."""

        del connection
        del credentials
        del input_payload
        del connector_configuration

        raise ConnectorCapabilityNotSupportedError(
            f"Connector '{self.key}' does not support "
            "the inventory.check capability."
        )

    async def update_inventory(
        self,
        *,
        connection: ConnectedSystem,
        credentials: dict[str, str],
        input_payload: dict[str, Any],
        connector_configuration: dict[str, Any],
    ) -> ConnectorActionResult:
        """Update inventory in a remote commerce system."""

        del connection
        del credentials
        del input_payload
        del connector_configuration

        raise ConnectorCapabilityNotSupportedError(
            f"Connector '{self.key}' does not support "
            "the inventory.update capability."
        )

    async def list_orders(
        self,
        *,
        connection: ConnectedSystem,
        credentials: dict[str, str],
        input_payload: dict[str, Any],
        connector_configuration: dict[str, Any],
    ) -> ConnectorActionResult:
        """
        List orders belonging to a verified customer.

        Connector implementations must ensure that orders from
        another customer are never returned.
        """

        del connection
        del credentials
        del input_payload
        del connector_configuration

        raise ConnectorCapabilityNotSupportedError(
            f"Connector '{self.key}' does not support "
            "the orders.list capability."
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
        Resolve an order while enforcing customer ownership.

        Connector implementations must not return an order belonging
        to another customer.
        """

        del connection
        del credentials
        del input_payload
        del connector_configuration

        raise ConnectorCapabilityNotSupportedError(
            f"Connector '{self.key}' does not support "
            "customer order resolution."
        )

    async def cancel_order(
        self,
        *,
        connection: ConnectedSystem,
        credentials: dict[str, str],
        input_payload: dict[str, Any],
        connector_configuration: dict[str, Any],
    ) -> ConnectorActionResult:
        """Cancel an eligible order."""

        del connection
        del credentials
        del input_payload
        del connector_configuration

        raise ConnectorCapabilityNotSupportedError(
            f"Connector '{self.key}' does not support "
            "the orders.cancel capability."
        )
    async def execute_customer_action(
        self, *, connection, credentials, input_payload, connector_configuration
    ) -> ConnectorActionResult:
        """Default unsupported customer operation (Shopify and future connectors)."""
        raise ConnectorCapabilityNotSupportedError(
            f"Connector '{self.key}' does not implement this customer capability."
        )
