"""Domain-neutral handler for explicit customer ecommerce capabilities.

A separate registered capability/permission/policy exists for EVERY action.
The model cannot choose a remote endpoint, customer ID, or arbitrary method.
"""
from dataclasses import dataclass
from typing import Any

from app.capabilities.base import BaseCapabilityHandler, CapabilityHandlerResult
from app.capabilities.exceptions import CapabilityHandlerInputError, CapabilityHandlerRemoteError
from app.connectors.exceptions import ConnectorAdapterError, ConnectorInputError


@dataclass(frozen=True)
class CustomerActionSpec:
    key: str
    name: str
    description: str
    action_type: str = "read"
    risk_level: str = "low"

    @property
    def implementation_key(self) -> str:
        return f"commerce.{self.key}"

    @property
    def execution_mode(self) -> str:
        return "customer_confirmation" if self.action_type == "write" and self.risk_level == "high" else "direct"

    @property
    def module_key(self) -> str:
        return self.key.split(".")[0]


CUSTOMER_ACTION_SPECS = (
    CustomerActionSpec("wishlist.list", "List Wishlist", "Read the verified customer's wishlist"),
    CustomerActionSpec("wishlist.check", "Check Wishlist", "Check whether an exact product appears in the customer's wishlist"),
    CustomerActionSpec("wishlist.add", "Add to Wishlist", "Save an unambiguous product in the customer's wishlist", "write", "medium"),
    CustomerActionSpec("wishlist.remove", "Remove from Wishlist", "Remove a verified wishlist item", "write", "medium"),
    CustomerActionSpec("wishlist.move_to_cart", "Move Wishlist to Cart", "Move one owned wishlist product into the customer's cart", "write", "high"),
    CustomerActionSpec("addresses.list", "List Addresses", "Read the customer's saved delivery addresses"),
    CustomerActionSpec("addresses.add", "Add Address", "Create a delivery address in the customer's account", "write", "high"),
    CustomerActionSpec("addresses.update", "Update Address", "Update one owned delivery address", "write", "high"),
    CustomerActionSpec("addresses.delete", "Delete Address", "Delete one owned delivery address", "write", "high"),
    CustomerActionSpec("shipping.methods", "Shipping Methods", "List shipping methods and COD availability for a verified customer address"),
    CustomerActionSpec("checkout.quote", "Checkout Quote", "Calculate the verified customer cart total and delivery charges before order confirmation"),
    CustomerActionSpec("checkout.place", "Place COD Order", "Create a real order after verified customer confirmation", "write", "high"),
    CustomerActionSpec("coupons.list", "List Coupons", "Show available coupons for the customer"),
    CustomerActionSpec("coupons.validate", "Validate Coupon", "Calculate whether a coupon applies to the current cart"),
    CustomerActionSpec("shipments.list", "List Shipments", "List shipments belonging to the verified customer"),
    CustomerActionSpec("shipments.track", "Track Shipment", "Track a shipment belonging to the customer's order"),
    CustomerActionSpec("returns.list", "List Returns", "List the customer's return requests"),
    CustomerActionSpec("returns.create", "Create Return", "Submit a return request for an owned delivered order and selected items", "write", "high"),
    CustomerActionSpec("returns.cancel", "Cancel Return", "Cancel an owned return request when eligible", "write", "high"),
    CustomerActionSpec("tickets.list", "List Tickets", "Read the customer's support tickets"),
    CustomerActionSpec("tickets.create", "Create Ticket", "Create a support request for the verified customer", "write", "medium"),
    CustomerActionSpec("tickets.reply", "Reply to Ticket", "Reply to the customer's own support ticket", "write", "medium"),
    CustomerActionSpec("tickets.close", "Close Ticket", "Close the customer's own support ticket", "write", "high"),
)

CUSTOMER_ACTION_BY_KEY = {spec.key: spec for spec in CUSTOMER_ACTION_SPECS}


class CustomerActionHandler(BaseCapabilityHandler):
    """Authorized execution of one fixed customer action through any capable connector."""

    def __init__(self, spec: CustomerActionSpec):
        self.spec = spec
        self.implementation_key = spec.implementation_key

    async def execute(
        self,
        *,
        connector_adapter,
        connection,
        credentials: dict[str, str],
        input_payload: dict[str, Any],
        policy_settings: dict[str, Any],
        connector_configuration: dict[str, Any],
    ) -> CapabilityHandlerResult:
        del policy_settings
        if input_payload.get("requester_type") != "customer" or input_payload.get("identity_source") != "verified_backend_requester":
            raise CapabilityHandlerInputError("A verified backend customer session is required.")
        customer_id = input_payload.get("verified_customer_id")
        if not isinstance(customer_id, str) or not customer_id.strip():
            raise CapabilityHandlerInputError("Verified customer identity is missing.")

        arguments = {key: value for key, value in input_payload.items() if key not in {
            "requester_type", "identity_source", "verified_customer_id", "customer_id", "idempotency_key"
        }}

        # Only checkout.place receives the trusted execution key.
        # capability_execution.py generates/injects this key.
        if self.spec.key == "checkout.place":
            trusted_key = input_payload.get("idempotency_key")
            if (
                not isinstance(trusted_key, str)
                or not trusted_key.strip()
            ):
                raise CapabilityHandlerInputError(
                    "Trusted checkout execution key is missing."
                )
            arguments["idempotency_key"] = trusted_key.strip()

        try:
            result = await connector_adapter.execute_customer_action(
                connection=connection,
                credentials=credentials,
                input_payload={
                    "action": self.spec.key,
                    "verified_customer_id": customer_id.strip(),
                    "arguments": arguments,
                },
                connector_configuration=connector_configuration,
            )
        except ConnectorInputError as exc:
            raise CapabilityHandlerInputError(str(exc)) from exc
        except ConnectorAdapterError as exc:
            raise CapabilityHandlerRemoteError(str(exc)) from exc

        return CapabilityHandlerResult(
            message=result.message,
            output_payload={"connector_key": connector_adapter.key, **result.output_payload},
        )
