from typing import Any
from uuid import NAMESPACE_URL, uuid5

from app.connectors.base import ConnectorActionResult
from app.connectors.exceptions import (
    ConnectorInputError,
    ConnectorRemoteError,
)
from app.connectors.shopify import ShopifyConnectorAdapter
from app.core.config import settings
from app.models.connected_system import ConnectedSystem


class ShopifyInventoryConnectorAdapter(
    ShopifyConnectorAdapter
):
    """Extend the Shopify connector with inventory-write support."""

    _inventory_update_context_query = """
    query EngagePilotInventoryUpdateContext(
      $id: ID!
    ) {
      productVariant(id: $id) {
        id
        title
        sku

        product {
          id
          title
          handle
        }

        inventoryItem {
          id
          tracked

          inventoryLevels(
            first: 100,
            includeInactive: false
          ) {
            nodes {
              id
              isActive

              location {
                id
              }

              quantities(
                names: ["available"]
              ) {
                name
                quantity
              }
            }
          }
        }
      }
    }
    """

    _inventory_set_mutation = """
    mutation EngagePilotInventorySet(
      $input: InventorySetQuantitiesInput!,
      $idempotencyKey: String!
    ) {
      inventorySetQuantities(
        input: $input
      ) @idempotent(
        key: $idempotencyKey
      ) {
        inventoryAdjustmentGroup {
          createdAt
          reason
          referenceDocumentUri

          changes {
            name
            delta
            quantityAfterChange
          }
        }

        userErrors {
          code
          field
          message
        }
      }
    }
    """

    @staticmethod
    def get_admin_endpoint(
        shop_domain: str,
    ) -> str:
        """Return the Shopify Admin GraphQL endpoint."""

        return (
            f"https://{shop_domain}/admin/api/"
            f"{settings.shopify_api_version}/graphql.json"
        )

    @staticmethod
    def get_admin_headers(
        access_token: str,
    ) -> dict[str, str]:
        """Return Shopify Admin API request headers."""

        return {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "X-Shopify-Access-Token": access_token,
        }

    @staticmethod
    def extract_available_quantity(
        inventory_level: dict[str, Any],
    ) -> int:
        """Return available quantity from one inventory level."""

        quantities = inventory_level.get(
            "quantities"
        )

        if not isinstance(quantities, list):
            raise ConnectorRemoteError(
                "Shopify did not return inventory quantities."
            )

        for quantity_record in quantities:
            if not isinstance(
                quantity_record,
                dict,
            ):
                continue

            if quantity_record.get("name") != "available":
                continue

            quantity = quantity_record.get(
                "quantity"
            )

            if (
                not isinstance(quantity, int)
                or isinstance(quantity, bool)
            ):
                raise ConnectorRemoteError(
                    "Shopify returned an invalid available "
                    "inventory quantity."
                )

            return quantity

        raise ConnectorRemoteError(
            "Shopify did not return the available "
            "inventory quantity."
        )

    @classmethod
    def select_inventory_level(
        cls,
        inventory_levels: list[Any],
        requested_location_id: str | None,
    ) -> tuple[
        dict[str, Any],
        str,
        int,
    ]:
        """
        Select the correct Shopify inventory level.

        If the variant is available at multiple locations,
        a location_id must be provided instead of guessing.
        """

        valid_levels: list[dict[str, Any]] = []

        for inventory_level in inventory_levels:
            if not isinstance(
                inventory_level,
                dict,
            ):
                continue

            if inventory_level.get(
                "isActive",
                True,
            ) is False:
                continue

            location = inventory_level.get(
                "location"
            )

            if not isinstance(location, dict):
                continue

            location_id = location.get("id")

            if (
                not isinstance(location_id, str)
                or not location_id
            ):
                continue

            valid_levels.append(
                inventory_level
            )

        if not valid_levels:
            raise ConnectorInputError(
                "This Shopify variant is not stocked at "
                "an active inventory location."
            )

        selected_level: dict[str, Any] | None = None

        if requested_location_id is not None:
            for inventory_level in valid_levels:
                location = inventory_level[
                    "location"
                ]

                if (
                    location.get("id")
                    == requested_location_id
                ):
                    selected_level = inventory_level
                    break

            if selected_level is None:
                raise ConnectorInputError(
                    "The requested Shopify location is not "
                    "an active inventory location for this variant."
                )

        elif len(valid_levels) == 1:
            selected_level = valid_levels[0]

        else:
            raise ConnectorInputError(
                "This variant is stocked at multiple Shopify "
                "locations. A location_id is required before "
                "inventory can be changed."
            )

        selected_location = selected_level[
            "location"
        ]

        selected_location_id = selected_location[
            "id"
        ]

        current_quantity = cls.extract_available_quantity(
            selected_level
        )

        return (
            selected_level,
            selected_location_id,
            current_quantity,
        )

    @staticmethod
    def build_idempotency_key(
        source_key: str,
    ) -> str:
        """Convert an EngagePilot key into a stable Shopify UUID."""

        return str(
            uuid5(
                NAMESPACE_URL,
                f"engagepilot:{source_key}",
            )
        )

    async def update_inventory(
        self,
        *,
        connection: ConnectedSystem,
        credentials: dict[str, str],
        input_payload: dict[str, Any],
        connector_configuration: dict[str, Any],
    ) -> ConnectorActionResult:
        """Set a Shopify variant's available inventory quantity."""

        del connector_configuration

        item_id = input_payload.get(
            "item_id"
        )

        quantity = input_payload.get(
            "quantity"
        )

        location_id = input_payload.get(
            "location_id"
        )

        supplied_idempotency_key = (
            input_payload.get(
                "idempotency_key"
            )
        )

        if (
            not isinstance(item_id, str)
            or not item_id.strip()
        ):
            raise ConnectorInputError(
                "A valid Shopify ProductVariant item_id "
                "is required."
            )

        item_id = item_id.strip()

        if (
            not isinstance(quantity, int)
            or isinstance(quantity, bool)
            or quantity < 0
        ):
            raise ConnectorInputError(
                "quantity must be a whole number greater "
                "than or equal to zero."
            )

        if location_id is not None:
            if (
                not isinstance(location_id, str)
                or not location_id.strip()
            ):
                raise ConnectorInputError(
                    "location_id must be a valid Shopify "
                    "location ID."
                )

            location_id = location_id.strip()

        if supplied_idempotency_key is not None:
            if (
                not isinstance(
                    supplied_idempotency_key,
                    str,
                )
                or not supplied_idempotency_key.strip()
            ):
                raise ConnectorInputError(
                    "idempotency_key must be a valid string."
                )

            supplied_idempotency_key = (
                supplied_idempotency_key.strip()
            )

        shop_domain = self.get_shop_domain(
            credentials
        )

        access_token = self.get_admin_access_token(
            credentials
        )

        endpoint = self.get_admin_endpoint(
            shop_domain
        )

        headers = self.get_admin_headers(
            access_token
        )

        # ---------------------------------------------------------
        # Step 1:
        # Resolve ProductVariant -> InventoryItem -> Location.
        # ---------------------------------------------------------

        context_payload = (
            await self.perform_graphql_request(
                endpoint=endpoint,
                headers=headers,
                request_payload={
                    "query": (
                        self._inventory_update_context_query
                    ),
                    "variables": {
                        "id": item_id,
                    },
                },
                service_name="Shopify Admin API",
            )
        )

        graphql_errors = context_payload.get(
            "errors"
        )

        if graphql_errors:
            raise ConnectorRemoteError(
                self.extract_graphql_error_message(
                    graphql_errors,
                    default_message=(
                        "Shopify inventory lookup returned errors."
                    ),
                )
            )

        context_data = context_payload.get(
            "data"
        )

        if not isinstance(context_data, dict):
            raise ConnectorRemoteError(
                "Shopify inventory lookup did not include data."
            )

        variant = context_data.get(
            "productVariant"
        )

        if not isinstance(variant, dict):
            raise ConnectorInputError(
                "The supplied item_id is not a valid Shopify "
                "ProductVariant ID."
            )

        inventory_item = variant.get(
            "inventoryItem"
        )

        if not isinstance(inventory_item, dict):
            raise ConnectorRemoteError(
                "Shopify did not return the variant inventory item."
            )

        if inventory_item.get("tracked") is not True:
            raise ConnectorInputError(
                "Shopify inventory tracking is disabled "
                "for this variant."
            )

        inventory_item_id = inventory_item.get(
            "id"
        )

        if (
            not isinstance(inventory_item_id, str)
            or not inventory_item_id
        ):
            raise ConnectorRemoteError(
                "Shopify did not return a valid inventory item ID."
            )

        inventory_level_connection = (
            inventory_item.get(
                "inventoryLevels"
            )
        )

        if not isinstance(
            inventory_level_connection,
            dict,
        ):
            raise ConnectorRemoteError(
                "Shopify did not return inventory levels."
            )

        inventory_levels = (
            inventory_level_connection.get(
                "nodes"
            )
        )

        if not isinstance(inventory_levels, list):
            raise ConnectorRemoteError(
                "Shopify returned invalid inventory levels."
            )

        (
            _selected_level,
            selected_location_id,
            previous_quantity,
        ) = self.select_inventory_level(
            inventory_levels,
            location_id,
        )

        product = variant.get(
            "product"
        )

        product_title = None
        product_id = None

        if isinstance(product, dict):
            raw_product_title = product.get(
                "title"
            )

            raw_product_id = product.get(
                "id"
            )

            if isinstance(
                raw_product_title,
                str,
            ):
                product_title = raw_product_title

            if isinstance(
                raw_product_id,
                str,
            ):
                product_id = raw_product_id

        variant_title = variant.get(
            "title"
        )

        if not isinstance(
            variant_title,
            str,
        ):
            variant_title = None

        sku = variant.get(
            "sku"
        )

        if not isinstance(
            sku,
            str,
        ):
            sku = None

        # ---------------------------------------------------------
        # If Shopify already has the desired quantity, do nothing.
        # ---------------------------------------------------------

        if previous_quantity == quantity:
            return ConnectorActionResult(
                message=(
                    "Shopify inventory is already set to "
                    f"{quantity} units."
                ),
                output_payload={
                    "status": "unchanged",
                    "item_id": item_id,
                    "product_id": product_id,
                    "product_title": product_title,
                    "variant_title": variant_title,
                    "sku": sku,
                    "inventory_item_id": (
                        inventory_item_id
                    ),
                    "location_id": (
                        selected_location_id
                    ),
                    "previous_quantity": (
                        previous_quantity
                    ),
                    "quantity": quantity,
                    "delta": 0,
                },
            )

        # ---------------------------------------------------------
        # Stable Shopify idempotency key.
        # ---------------------------------------------------------

        idempotency_source = (
            supplied_idempotency_key
            or f"capability-execution:{connection.id}:{item_id}"
        )

        idempotency_key = self.build_idempotency_key(
            idempotency_source
        )

        # ---------------------------------------------------------
        # Step 2:
        # Perform the real inventory mutation.
        #
        # changeFromQuantity protects against another process
        # changing stock between our read and write.
        # ---------------------------------------------------------

        mutation_payload = (
            await self.perform_graphql_request(
                endpoint=endpoint,
                headers=headers,
                request_payload={
                    "query": (
                        self._inventory_set_mutation
                    ),
                    "variables": {
                        "input": {
                            "name": "available",
                            "reason": "correction",
                            "referenceDocumentUri": (
                                "gid://engagepilot/"
                                "InventoryUpdate/"
                                f"{connection.id}"
                            ),
                            "quantities": [
                                {
                                    "inventoryItemId": (
                                        inventory_item_id
                                    ),
                                    "locationId": (
                                        selected_location_id
                                    ),
                                    "quantity": quantity,
                                    "changeFromQuantity": (
                                        previous_quantity
                                    ),
                                }
                            ],
                        },
                        "idempotencyKey": (
                            idempotency_key
                        ),
                    },
                },
                service_name="Shopify Admin API",
            )
        )

        graphql_errors = mutation_payload.get(
            "errors"
        )

        if graphql_errors:
            raise ConnectorRemoteError(
                self.extract_graphql_error_message(
                    graphql_errors,
                    default_message=(
                        "Shopify inventory update returned errors."
                    ),
                )
            )

        mutation_data = mutation_payload.get(
            "data"
        )

        if not isinstance(mutation_data, dict):
            raise ConnectorRemoteError(
                "Shopify inventory update did not include data."
            )

        mutation_result = mutation_data.get(
            "inventorySetQuantities"
        )

        if not isinstance(
            mutation_result,
            dict,
        ):
            raise ConnectorRemoteError(
                "Shopify inventory update returned "
                "an invalid result."
            )

        user_errors = mutation_result.get(
            "userErrors"
        )

        if (
            isinstance(user_errors, list)
            and user_errors
        ):
            error_message = (
                self.extract_graphql_error_message(
                    user_errors,
                    default_message=(
                        "Shopify rejected the inventory update."
                    ),
                )
            )

            raise ConnectorRemoteError(
                error_message
            )

        adjustment_group = (
            mutation_result.get(
                "inventoryAdjustmentGroup"
            )
        )

        change_details = None

        if isinstance(
            adjustment_group,
            dict,
        ):
            changes = adjustment_group.get(
                "changes"
            )

            if isinstance(changes, list):
                for change in changes:
                    if (
                        isinstance(change, dict)
                        and change.get("name")
                        == "available"
                    ):
                        change_details = change
                        break

        delta = quantity - previous_quantity

        if isinstance(
            change_details,
            dict,
        ):
            returned_delta = (
                change_details.get(
                    "delta"
                )
            )

            if (
                isinstance(
                    returned_delta,
                    int,
                )
                and not isinstance(
                    returned_delta,
                    bool,
                )
            ):
                delta = returned_delta

        return ConnectorActionResult(
            message=(
                "Shopify inventory quantity "
                "updated successfully."
            ),
            output_payload={
                "status": "updated",
                "item_id": item_id,
                "product_id": product_id,
                "product_title": product_title,
                "variant_title": variant_title,
                "sku": sku,
                "inventory_item_id": (
                    inventory_item_id
                ),
                "location_id": (
                    selected_location_id
                ),
                "previous_quantity": (
                    previous_quantity
                ),
                "quantity": quantity,
                "delta": delta,
                "idempotency_key": (
                    idempotency_key
                ),
            },
        )