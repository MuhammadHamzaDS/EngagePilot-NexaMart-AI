from __future__ import annotations

import asyncio
import re
from typing import Any

import httpx

from app.connectors.base import (
    ConnectorActionResult,
)
from app.connectors.exceptions import (
    ConnectorAuthenticationError,
    ConnectorConfigurationError,
    ConnectorInputError,
    ConnectorNetworkError,
    ConnectorRemoteError,
)
from app.connectors.shopify import (
    SHOPIFY_DOMAIN_PATTERN,
)
from app.connectors.shopify_inventory import (
    ShopifyInventoryConnectorAdapter,
)
from app.core.config import settings
from app.models.connected_system import (
    ConnectedSystem,
)


SHOPIFY_ORDER_GID_PREFIX = (
    "gid://shopify/Order/"
)

SHOPIFY_CUSTOMER_GID_PREFIX = (
    "gid://shopify/Customer/"
)

ORDER_REFERENCE_PATTERN = re.compile(
    r"^[A-Za-z0-9_-]{1,80}$"
)


class ShopifyOrdersConnectorAdapter(
    ShopifyInventoryConnectorAdapter
):
    """
    Shopify connector with order capabilities.

    Existing cart, product and inventory functionality is inherited
    from ShopifyInventoryConnectorAdapter.
    """

    _customer_orders_query = """
    query EngagePilotCustomerOrders(
      $first: Int!
      $query: String!
    ) {
      orders(
        first: $first
        query: $query
        sortKey: CREATED_AT
        reverse: true
      ) {
        nodes {
          id
          name
          createdAt
          cancelledAt
          closed
          closedAt
          confirmed
          displayFinancialStatus
          displayFulfillmentStatus
          fullyPaid
          restockable

          totalPriceSet {
            shopMoney {
              amount
              currencyCode
            }
          }

          currentTotalPriceSet {
            shopMoney {
              amount
              currencyCode
            }
          }

          lineItems(first: 50) {
            nodes {
              id
              title
              name
              quantity
              currentQuantity
              unfulfilledQuantity
              refundableQuantity
              restockable
              sku
              variantTitle

              originalUnitPriceSet {
                shopMoney {
                  amount
                  currencyCode
                }
              }

              product {
                id
                title
              }

              variant {
                id
                title
                sku
              }
            }
          }
        }
      }
    }
    """

    _customer_order_query = """
    query EngagePilotCustomerOrder(
      $query: String!
    ) {
      orders(
        first: 5
        query: $query
        sortKey: CREATED_AT
        reverse: true
      ) {
        nodes {
          id
          name
          createdAt
          cancelledAt
          closed
          closedAt
          confirmed
          displayFinancialStatus
          displayFulfillmentStatus
          fullyPaid
          restockable

          totalPriceSet {
            shopMoney {
              amount
              currencyCode
            }
          }

          currentTotalPriceSet {
            shopMoney {
              amount
              currencyCode
            }
          }

          lineItems(first: 50) {
            nodes {
              id
              title
              name
              quantity
              currentQuantity
              unfulfilledQuantity
              refundableQuantity
              restockable
              sku
              variantTitle

              originalUnitPriceSet {
                shopMoney {
                  amount
                  currencyCode
                }
              }

              product {
                id
                title
              }

              variant {
                id
                title
                sku
              }
            }
          }
        }
      }
    }
    """

    _order_status_query = """
    query EngagePilotOrderStatus(
      $orderId: ID!
    ) {
      order(id: $orderId) {
        id
        name
        createdAt
        cancelledAt
        cancelReason
        closed
        closedAt
        confirmed
        displayFinancialStatus
        displayFulfillmentStatus
        fullyPaid
        restockable

        totalPriceSet {
          shopMoney {
            amount
            currencyCode
          }
        }

        currentTotalPriceSet {
          shopMoney {
            amount
            currencyCode
          }
        }

        lineItems(first: 50) {
          nodes {
            id
            title
            name
            quantity
            currentQuantity
            unfulfilledQuantity
            refundableQuantity
            restockable
            sku
            variantTitle

            product {
              id
              title
            }

            variant {
              id
              title
              sku
            }
          }
        }
      }
    }
    """

    _cancel_order_mutation = """
    mutation EngagePilotOrderCancel(
      $orderId: ID!
      $notifyCustomer: Boolean
      $refundMethod: OrderCancelRefundMethodInput!
      $restock: Boolean!
      $reason: OrderCancelReason!
      $staffNote: String
    ) {
      orderCancel(
        orderId: $orderId
        notifyCustomer: $notifyCustomer
        refundMethod: $refundMethod
        restock: $restock
        reason: $reason
        staffNote: $staffNote
      ) {
        job {
          id
          done
        }

        orderCancelUserErrors {
          field
          message
          code
        }
      }
    }
    """

    _job_query = """
    query EngagePilotCancellationJob(
      $jobId: ID!
    ) {
      job(id: $jobId) {
        id
        done
      }
    }
    """

    @staticmethod
    def _normalize_text(
        value: Any,
    ) -> str | None:
        """Normalize optional connector input."""

        if not isinstance(
            value,
            str,
        ):
            return None

        normalized_value = " ".join(
            value.split()
        ).strip()

        return (
            normalized_value
            or None
        )

    @staticmethod
    def _extract_numeric_shopify_id(
        value: str,
        *,
        gid_prefix: str,
        resource_name: str,
    ) -> str:
        """
        Convert a Shopify GID or numeric identifier to numeric ID.
        """

        normalized_value = (
            value.strip()
        )

        if normalized_value.startswith(
            gid_prefix
        ):
            numeric_id = (
                normalized_value[
                    len(gid_prefix):
                ]
            )
        else:
            numeric_id = (
                normalized_value
            )

        if not numeric_id.isdigit():
            raise ConnectorInputError(
                f"The verified Shopify {resource_name} ID "
                "is invalid."
            )

        return numeric_id

    @staticmethod
    def _normalize_order_reference(
        value: str,
    ) -> str:
        """Normalize customer-visible Shopify order reference."""

        normalized_value = (
            value.strip()
        )

        if normalized_value.startswith(
            "#"
        ):
            normalized_value = (
                normalized_value[1:]
            )

        if not ORDER_REFERENCE_PATTERN.fullmatch(
            normalized_value
        ):
            raise ConnectorInputError(
                "The order reference is invalid."
            )

        return normalized_value

    @staticmethod
    def _resolve_admin_context(
        credentials: dict[str, str],
    ) -> tuple[str, str, str]:
        """Resolve Shopify Admin API configuration."""

        shop_domain = (
            credentials.get(
                "shop_domain"
            )
            or ""
        ).strip().lower()

        access_token = (
            credentials.get(
                "access_token"
            )
            or ""
        ).strip()

        if not shop_domain:
            raise ConnectorConfigurationError(
                "Shopify shop_domain credential is missing."
            )

        if not SHOPIFY_DOMAIN_PATTERN.fullmatch(
            shop_domain
        ):
            raise ConnectorConfigurationError(
                "The Shopify shop domain is invalid."
            )

        if not access_token:
            raise ConnectorConfigurationError(
                "Shopify Admin API access token is missing."
            )

        api_version = getattr(
            settings,
            "shopify_admin_api_version",
            "2026-07",
        )

        api_version = (
            str(
                api_version
            ).strip()
            or "2026-07"
        )

        return (
            shop_domain,
            access_token,
            api_version,
        )

    async def _admin_graphql(
        self,
        *,
        credentials: dict[str, str],
        query: str,
        variables: dict[str, Any],
    ) -> dict[str, Any]:
        """Execute a Shopify Admin GraphQL request."""

        (
            shop_domain,
            access_token,
            api_version,
        ) = self._resolve_admin_context(
            credentials
        )

        url = (
            f"https://{shop_domain}"
            f"/admin/api/{api_version}"
            "/graphql.json"
        )

        try:
            async with httpx.AsyncClient(
                timeout=20.0,
            ) as client:
                response = await client.post(
                    url,
                    headers={
                        "Content-Type": (
                            "application/json"
                        ),
                        "X-Shopify-Access-Token": (
                            access_token
                        ),
                    },
                    json={
                        "query": query,
                        "variables": (
                            variables
                        ),
                    },
                )

        except httpx.TimeoutException as exc:
            raise ConnectorNetworkError(
                "Shopify Admin API request timed out."
            ) from exc

        except httpx.HTTPError as exc:
            raise ConnectorNetworkError(
                "Shopify Admin API could not be reached."
            ) from exc

        if response.status_code == 401:
            raise ConnectorAuthenticationError(
                "Shopify Admin API authentication failed "
                "(HTTP 401). The stored access token was rejected."
            )

        if response.status_code == 403:
            raise ConnectorAuthenticationError(
                "Shopify Admin API authorization failed "
                "(HTTP 403). The current app installation is not "
                "permitted to perform this request."
            )

        if response.status_code >= 400:
            raise ConnectorRemoteError(
                "Shopify Admin API returned HTTP "
                f"{response.status_code}."
            )

        try:
            response_payload = (
                response.json()
            )

        except ValueError as exc:
            raise ConnectorRemoteError(
                "Shopify returned an invalid JSON response."
            ) from exc

        graphql_errors = (
            response_payload.get(
                "errors"
            )
        )

        if graphql_errors:
            error_messages: list[str] = []

            for error in graphql_errors:
                if not isinstance(
                    error,
                    dict,
                ):
                    continue

                message = error.get(
                    "message"
                )

                if isinstance(
                    message,
                    str,
                ):
                    error_messages.append(
                        message
                    )

            raise ConnectorRemoteError(
                "; ".join(
                    error_messages
                )
                or (
                    "Shopify returned a GraphQL error."
                )
            )

        data = response_payload.get(
            "data"
        )

        if not isinstance(
            data,
            dict,
        ):
            raise ConnectorRemoteError(
                "Shopify response did not contain GraphQL data."
            )

        return data

    @staticmethod
    def _extract_shop_money(
        money_set: Any,
    ) -> dict[str, str | None]:
        """Normalize Shopify MoneyBag shopMoney."""

        if not isinstance(
            money_set,
            dict,
        ):
            return {
                "amount": None,
                "currency": None,
            }

        shop_money = (
            money_set.get(
                "shopMoney"
            )
        )

        if not isinstance(
            shop_money,
            dict,
        ):
            return {
                "amount": None,
                "currency": None,
            }

        amount = shop_money.get(
            "amount"
        )

        currency = shop_money.get(
            "currencyCode"
        )

        return {
            "amount": (
                str(amount)
                if amount is not None
                else None
            ),
            "currency": (
                str(currency)
                if currency is not None
                else None
            ),
        }

    @classmethod
    def _normalize_line_item(
        cls,
        line_item: dict[str, Any],
    ) -> dict[str, Any]:
        """Normalize one Shopify order line item."""

        product = line_item.get(
            "product"
        )

        if not isinstance(
            product,
            dict,
        ):
            product = {}

        variant = line_item.get(
            "variant"
        )

        if not isinstance(
            variant,
            dict,
        ):
            variant = {}

        unit_price = (
            cls._extract_shop_money(
                line_item.get(
                    "originalUnitPriceSet"
                )
            )
        )

        product_title = (
            product.get(
                "title"
            )
            or line_item.get(
                "title"
            )
            or line_item.get(
                "name"
            )
        )

        variant_title = (
            line_item.get(
                "variantTitle"
            )
            or variant.get(
                "title"
            )
        )

        if (
            variant_title
            == "Default Title"
        ):
            variant_title = None

        sku = (
            line_item.get(
                "sku"
            )
            or variant.get(
                "sku"
            )
        )

        return {
            "line_item_id": (
                line_item.get(
                    "id"
                )
            ),
            "product_id": (
                product.get(
                    "id"
                )
            ),
            "variant_id": (
                variant.get(
                    "id"
                )
            ),
            "product_title": (
                product_title
            ),
            "variant_title": (
                variant_title
            ),
            "sku": sku,
            "quantity": (
                line_item.get(
                    "quantity"
                )
            ),
            "current_quantity": (
                line_item.get(
                    "currentQuantity"
                )
            ),
            "unfulfilled_quantity": (
                line_item.get(
                    "unfulfilledQuantity"
                )
            ),
            "refundable_quantity": (
                line_item.get(
                    "refundableQuantity"
                )
            ),
            "restockable": (
                line_item.get(
                    "restockable"
                )
                is True
            ),
            "unit_price": (
                unit_price[
                    "amount"
                ]
            ),
            "currency": (
                unit_price[
                    "currency"
                ]
            ),
        }

    @classmethod
    def _normalize_order(
        cls,
        order: dict[str, Any],
    ) -> dict[str, Any]:
        """Normalize a Shopify Order for agent consumption."""

        total_money = (
            cls._extract_shop_money(
                order.get(
                    "totalPriceSet"
                )
            )
        )

        current_total_money = (
            cls._extract_shop_money(
                order.get(
                    "currentTotalPriceSet"
                )
            )
        )

        line_items_connection = (
            order.get(
                "lineItems"
            )
        )

        if isinstance(
            line_items_connection,
            dict,
        ):
            raw_items = (
                line_items_connection.get(
                    "nodes"
                )
            )
        else:
            raw_items = []

        if not isinstance(
            raw_items,
            list,
        ):
            raw_items = []

        items = [
            cls._normalize_line_item(
                line_item
            )
            for line_item in raw_items
            if isinstance(
                line_item,
                dict,
            )
        ]

        cancelled_at = (
            order.get(
                "cancelledAt"
            )
        )

        fulfillment_status = (
            order.get(
                "displayFulfillmentStatus"
            )
        )

        financial_status = (
            order.get(
                "displayFinancialStatus"
            )
        )

        is_cancelled = (
            cancelled_at is not None
        )

        # This is a UI hint only.
        # Shopify remains the final cancellation authority.
        potentially_cancellable = (
            not is_cancelled
        )

        return {
            "order_id": (
                order.get(
                    "id"
                )
            ),
            "order_name": (
                order.get(
                    "name"
                )
            ),
            "created_at": (
                order.get(
                    "createdAt"
                )
            ),
            "cancelled_at": (
                cancelled_at
            ),
            "closed": (
                order.get(
                    "closed"
                )
                is True
            ),
            "closed_at": (
                order.get(
                    "closedAt"
                )
            ),
            "confirmed": (
                order.get(
                    "confirmed"
                )
                is True
            ),
            "financial_status": (
                financial_status
            ),
            "fulfillment_status": (
                fulfillment_status
            ),
            "fully_paid": (
                order.get(
                    "fullyPaid"
                )
                is True
            ),
            "restockable": (
                order.get(
                    "restockable"
                )
                is True
            ),
            "total_amount": (
                total_money[
                    "amount"
                ]
            ),
            "currency": (
                total_money[
                    "currency"
                ]
            ),
            "current_total_amount": (
                current_total_money[
                    "amount"
                ]
            ),
            "current_total_currency": (
                current_total_money[
                    "currency"
                ]
            ),
            "item_count": (
                len(
                    items
                )
            ),
            "items": items,
            "is_cancelled": (
                is_cancelled
            ),
            "potentially_cancellable": (
                potentially_cancellable
            ),
        }

    async def list_orders(
        self,
        *,
        connection: ConnectedSystem,
        credentials: dict[str, str],
        input_payload: dict[str, Any],
        connector_configuration: dict[str, Any],
    ) -> ConnectorActionResult:
        """
        List recent orders belonging only to the verified customer.
        """

        del connection
        del connector_configuration

        verified_customer_id = (
            self._normalize_text(
                input_payload.get(
                    "verified_customer_id"
                )
            )
        )

        if verified_customer_id is None:
            raise ConnectorInputError(
                "A verified customer identity is required."
            )

        customer_numeric_id = (
            self._extract_numeric_shopify_id(
                verified_customer_id,
                gid_prefix=(
                    SHOPIFY_CUSTOMER_GID_PREFIX
                ),
                resource_name=(
                    "Customer"
                ),
            )
        )

        limit = input_payload.get(
            "limit",
            10,
        )

        if (
            not isinstance(
                limit,
                int,
            )
            or isinstance(
                limit,
                bool,
            )
        ):
            limit = 10

        limit = max(
            1,
            min(
                25,
                limit,
            ),
        )

        include_cancelled = (
            input_payload.get(
                "include_cancelled"
            )
            is True
        )

        search_query = (
            f"customer_id:{customer_numeric_id}"
        )

        data = await self._admin_graphql(
            credentials=credentials,
            query=(
                self._customer_orders_query
            ),
            variables={
                "first": limit,
                "query": (
                    search_query
                ),
            },
        )

        orders_connection = (
            data.get(
                "orders"
            )
        )

        if not isinstance(
            orders_connection,
            dict,
        ):
            raise ConnectorRemoteError(
                "Shopify returned an invalid orders response."
            )

        raw_orders = (
            orders_connection.get(
                "nodes"
            )
        )

        if not isinstance(
            raw_orders,
            list,
        ):
            raise ConnectorRemoteError(
                "Shopify returned an invalid order list."
            )

        normalized_orders = [
            self._normalize_order(
                order
            )
            for order in raw_orders
            if isinstance(
                order,
                dict,
            )
        ]

        if not include_cancelled:
            normalized_orders = [
                order
                for order in normalized_orders
                if not order[
                    "is_cancelled"
                ]
            ]

        cancellable_orders = [
            order
            for order in normalized_orders
            if order[
                "potentially_cancellable"
            ]
        ]

        return ConnectorActionResult(
            message=(
                "Customer orders retrieved successfully."
            ),
            output_payload={
                "verified_customer_id": (
                    verified_customer_id
                ),
                "orders": (
                    normalized_orders
                ),
                "count": (
                    len(
                        normalized_orders
                    )
                ),
                "cancellable_count": (
                    len(
                        cancellable_orders
                    )
                ),
                "include_cancelled": (
                    include_cancelled
                ),
            },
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
        Resolve an order only inside the verified customer's orders.

        Ownership is enforced by including customer_id in the
        Shopify order search query.
        """

        del connection
        del connector_configuration

        order_reference = (
            self._normalize_text(
                input_payload.get(
                    "order_reference"
                )
            )
        )

        verified_customer_id = (
            self._normalize_text(
                input_payload.get(
                    "verified_customer_id"
                )
            )
        )

        if order_reference is None:
            raise ConnectorInputError(
                "An order number or order reference is required."
            )

        if verified_customer_id is None:
            raise ConnectorInputError(
                "A verified customer identity is required."
            )

        customer_numeric_id = (
            self._extract_numeric_shopify_id(
                verified_customer_id,
                gid_prefix=(
                    SHOPIFY_CUSTOMER_GID_PREFIX
                ),
                resource_name=(
                    "Customer"
                ),
            )
        )

        if order_reference.startswith(
            SHOPIFY_ORDER_GID_PREFIX
        ):
            order_numeric_id = (
                self._extract_numeric_shopify_id(
                    order_reference,
                    gid_prefix=(
                        SHOPIFY_ORDER_GID_PREFIX
                    ),
                    resource_name=(
                        "Order"
                    ),
                )
            )

            search_query = (
                f"id:{order_numeric_id} "
                f"customer_id:{customer_numeric_id}"
            )

        else:
            normalized_reference = (
                self._normalize_order_reference(
                    order_reference
                )
            )

            search_query = (
                f"name:{normalized_reference} "
                f"customer_id:{customer_numeric_id}"
            )

        data = await self._admin_graphql(
            credentials=credentials,
            query=(
                self._customer_order_query
            ),
            variables={
                "query": (
                    search_query
                ),
            },
        )

        orders_connection = (
            data.get(
                "orders"
            )
        )

        if not isinstance(
            orders_connection,
            dict,
        ):
            raise ConnectorRemoteError(
                "Shopify returned an invalid orders response."
            )

        orders = (
            orders_connection.get(
                "nodes"
            )
        )

        if not isinstance(
            orders,
            list,
        ):
            raise ConnectorRemoteError(
                "Shopify returned an invalid order list."
            )

        valid_orders = [
            order
            for order in orders
            if isinstance(
                order,
                dict,
            )
        ]

        if not valid_orders:
            raise ConnectorInputError(
                "No matching order was found for "
                "the verified customer."
            )

        if len(
            valid_orders
        ) > 1:
            raise ConnectorInputError(
                "More than one order matched this reference. "
                "Please provide the exact order number."
            )

        normalized_order = (
            self._normalize_order(
                valid_orders[0]
            )
        )

        order_id = (
            normalized_order.get(
                "order_id"
            )
        )

        if (
            not isinstance(
                order_id,
                str,
            )
            or not order_id.startswith(
                SHOPIFY_ORDER_GID_PREFIX
            )
        ):
            raise ConnectorRemoteError(
                "Shopify returned an invalid Order ID."
            )

        allow_cancelled = (
            input_payload.get(
                "allow_cancelled"
            )
            is True
        )

        if (
            normalized_order[
                "is_cancelled"
            ]
            and not allow_cancelled
        ):
            raise ConnectorInputError(
                "This order has already been cancelled."
            )

        return ConnectorActionResult(
            message=(
                "Verified customer order resolved successfully."
            ),
            output_payload={
                **normalized_order,
                "verified_customer_id": (
                    verified_customer_id
                ),
                "ownership_verified": (
                    True
                ),
            },
        )

    async def _get_order_status(
        self,
        *,
        credentials: dict[str, str],
        order_id: str,
    ) -> dict[str, Any]:
        """Fetch current Shopify order state."""

        data = await self._admin_graphql(
            credentials=credentials,
            query=(
                self._order_status_query
            ),
            variables={
                "orderId": (
                    order_id
                ),
            },
        )

        order = data.get(
            "order"
        )

        if order is None:
            raise ConnectorInputError(
                "The Shopify order no longer exists."
            )

        if not isinstance(
            order,
            dict,
        ):
            raise ConnectorRemoteError(
                "Shopify returned an invalid order response."
            )

        return order

    async def _wait_for_job(
        self,
        *,
        credentials: dict[str, str],
        job_id: str,
    ) -> bool:
        """Poll Shopify cancellation job for a short period."""

        maximum_attempts = 20
        polling_delay_seconds = (
            0.5
        )

        for attempt in range(
            maximum_attempts
        ):
            data = (
                await self._admin_graphql(
                    credentials=(
                        credentials
                    ),
                    query=(
                        self._job_query
                    ),
                    variables={
                        "jobId": (
                            job_id
                        ),
                    },
                )
            )

            job = data.get(
                "job"
            )

            if job is None:
                raise ConnectorRemoteError(
                    "Shopify cancellation job could not be found."
                )

            if not isinstance(
                job,
                dict,
            ):
                raise ConnectorRemoteError(
                    "Shopify returned an invalid cancellation job response."
                )

            if job.get(
                "done"
            ) is True:
                return True

            if (
                attempt
                < maximum_attempts - 1
            ):
                await asyncio.sleep(
                    polling_delay_seconds
                )

        return False

    async def cancel_order(
        self,
        *,
        connection: ConnectedSystem,
        credentials: dict[str, str],
        input_payload: dict[str, Any],
        connector_configuration: dict[str, Any],
    ) -> ConnectorActionResult:
        """Cancel one verified Shopify order."""

        del connection
        del connector_configuration

        order_id = (
            self._normalize_text(
                input_payload.get(
                    "order_id"
                )
            )
        )

        if (
            order_id is None
            or not order_id.startswith(
                SHOPIFY_ORDER_GID_PREFIX
            )
        ):
            raise ConnectorInputError(
                "A valid Shopify Order GID is required."
            )

        verified_customer_id = (
            self._normalize_text(
                input_payload.get(
                    "verified_customer_id"
                )
            )
        )

        if verified_customer_id is None:
            raise ConnectorInputError(
                "Verified customer identity is missing."
            )

        current_order = (
            await self._get_order_status(
                credentials=credentials,
                order_id=order_id,
            )
        )

        if (
            current_order.get(
                "cancelledAt"
            )
            is not None
        ):
            raise ConnectorInputError(
                "This order has already been cancelled."
            )

        financial_status = str(
            current_order.get(
                "displayFinancialStatus"
            )
            or ""
        ).strip().upper()

        refund_original_payment_methods = (
            input_payload.get(
                "refund_original_payment_methods"
            )
            is True
        )

        if (
            financial_status
            in {
                "PAID",
                "PARTIALLY_PAID",
            }
            and not refund_original_payment_methods
        ):
            raise ConnectorInputError(
                "The order is paid and requires a refund workflow "
                "before customer self-service cancellation "
                "can continue."
            )

        restock = (
            input_payload.get(
                "restock"
            )
            is True
        )

        notify_customer = (
            input_payload.get(
                "notify_customer"
            )
            is True
        )

        staff_note = (
            self._normalize_text(
                input_payload.get(
                    "staff_note"
                )
            )
        )

        if staff_note is not None:
            staff_note = (
                staff_note[:255]
            )

        data = await self._admin_graphql(
            credentials=credentials,
            query=(
                self._cancel_order_mutation
            ),
            variables={
                "orderId": (
                    order_id
                ),
                "notifyCustomer": (
                    notify_customer
                ),
                "refundMethod": {
                    "originalPaymentMethodsRefund": (
                        refund_original_payment_methods
                    )
                },
                "restock": (
                    restock
                ),
                "reason": (
                    "CUSTOMER"
                ),
                "staffNote": (
                    staff_note
                ),
            },
        )

        cancellation_payload = (
            data.get(
                "orderCancel"
            )
        )

        if not isinstance(
            cancellation_payload,
            dict,
        ):
            raise ConnectorRemoteError(
                "Shopify returned an invalid cancellation response."
            )

        user_errors = (
            cancellation_payload.get(
                "orderCancelUserErrors"
            )
        )

        if (
            isinstance(
                user_errors,
                list,
            )
            and user_errors
        ):
            messages: list[str] = []

            for error in user_errors:
                if not isinstance(
                    error,
                    dict,
                ):
                    continue

                message = error.get(
                    "message"
                )

                code = error.get(
                    "code"
                )

                if isinstance(
                    message,
                    str,
                ):
                    if code:
                        messages.append(
                            f"{message} ({code})"
                        )
                    else:
                        messages.append(
                            message
                        )

            raise ConnectorInputError(
                "; ".join(
                    messages
                )
                or (
                    "Shopify rejected the order cancellation."
                )
            )

        job = (
            cancellation_payload.get(
                "job"
            )
        )

        job_id: str | None = None
        job_done = False

        if isinstance(
            job,
            dict,
        ):
            raw_job_id = (
                job.get(
                    "id"
                )
            )

            if isinstance(
                raw_job_id,
                str,
            ):
                job_id = (
                    raw_job_id
                )

            job_done = (
                job.get(
                    "done"
                )
                is True
            )

        reconciliation_error: str | None = None

        if (
            job_id is not None
            and not job_done
        ):
            try:
                job_done = (
                    await self._wait_for_job(
                        credentials=(
                            credentials
                        ),
                        job_id=(
                            job_id
                        ),
                    )
                )

            except (
                ConnectorAuthenticationError,
                ConnectorNetworkError,
                ConnectorRemoteError,
            ) as exc:
                # Shopify already returned a Job from orderCancel, so
                # the remote mutation was accepted. A later polling
                # failure must not be recorded as a false local
                # execution failure.
                reconciliation_error = str(
                    exc
                )

        try:
            updated_order = (
                await self._get_order_status(
                    credentials=credentials,
                    order_id=order_id,
                )
            )

        except (
            ConnectorAuthenticationError,
            ConnectorNetworkError,
            ConnectorRemoteError,
        ) as exc:
            if job_id is None:
                raise

            status_error = str(
                exc
            )

            if reconciliation_error is None:
                reconciliation_error = (
                    status_error
                )
            else:
                reconciliation_error = (
                    f"{reconciliation_error} "
                    "Order verification also failed: "
                    f"{status_error}"
                )

            return ConnectorActionResult(
                message=(
                    "Shopify accepted the order cancellation "
                    "request, but final status verification is "
                    "still pending."
                ),
                output_payload={
                    "status": (
                        "cancellation_processing"
                    ),
                    "order_id": (
                        order_id
                    ),
                    "verified_customer_id": (
                        verified_customer_id
                    ),
                    "ownership_verified": (
                        True
                    ),
                    "restocked": (
                        restock
                    ),
                    "customer_notified": (
                        notify_customer
                    ),
                    "automatic_refund_requested": (
                        refund_original_payment_methods
                    ),
                    "shopify_mutation_accepted": (
                        True
                    ),
                    "shopify_job_id": (
                        job_id
                    ),
                    "shopify_job_done": (
                        job_done
                    ),
                    "reconciliation_required": (
                        True
                    ),
                    "reconciliation_error": (
                        reconciliation_error
                    ),
                },
            )

        cancelled_at = (
            updated_order.get(
                "cancelledAt"
            )
        )

        if cancelled_at is not None:
            action_status = (
                "cancelled"
            )
            reconciliation_error = None

            message = (
                "Shopify order cancelled successfully."
            )
        else:
            action_status = (
                "cancellation_processing"
            )

            message = (
                "Shopify accepted the cancellation request "
                "and it is still processing."
            )

        normalized_updated_order = (
            self._normalize_order(
                updated_order
            )
        )

        return ConnectorActionResult(
            message=message,
            output_payload={
                "status": (
                    action_status
                ),
                **normalized_updated_order,
                "cancel_reason": (
                    updated_order.get(
                        "cancelReason"
                    )
                ),
                "verified_customer_id": (
                    verified_customer_id
                ),
                "ownership_verified": (
                    True
                ),
                "restocked": (
                    restock
                ),
                "customer_notified": (
                    notify_customer
                ),
                "automatic_refund_requested": (
                    refund_original_payment_methods
                ),
                "shopify_mutation_accepted": (
                    True
                ),
                "shopify_job_id": (
                    job_id
                ),
                "shopify_job_done": (
                    job_done
                ),
                "reconciliation_required": (
                    cancelled_at is None
                ),
                "reconciliation_error": (
                    reconciliation_error
                ),
            },
        )