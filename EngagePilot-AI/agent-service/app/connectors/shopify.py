import re
from typing import Any

import httpx

from app.connectors.base import (
    BaseConnectorAdapter,
    ConnectorActionResult,
    ConnectorVerificationResult,
)
from app.connectors.exceptions import (
    ConnectorAuthenticationError,
    ConnectorConfigurationError,
    ConnectorInputError,
    ConnectorNetworkError,
    ConnectorRemoteError,
)
from app.core.config import settings
from app.models.connected_system import ConnectedSystem


SHOPIFY_DOMAIN_PATTERN = re.compile(
    r"^[a-z0-9][a-z0-9-]*\.myshopify\.com$"
)


class ShopifyConnectorAdapter(BaseConnectorAdapter):
    """Connect EngagePilot with Shopify stores."""

    key = "shopify"

    _verification_query = """
    query EngagePilotConnectionVerification {
      shop {
        id
        name
        myshopifyDomain
      }
    }
    """

    _cart_fields = """
          id
          totalQuantity
          checkoutUrl

          cost {
            subtotalAmount {
              amount
              currencyCode
            }

            totalAmount {
              amount
              currencyCode
            }
          }

          lines(first: 250) {
            pageInfo {
              hasNextPage
              endCursor
            }

            nodes {
              __typename
              id
              quantity

              ... on CartLine {
                instructions {
                  canRemove
                  canUpdateQuantity
                }
              }

              cost {
                amountPerQuantity {
                  amount
                  currencyCode
                }

                totalAmount {
                  amount
                  currencyCode
                }
              }

              merchandise {
                ... on ProductVariant {
                  id
                  title
                  sku

                  product {
                    id
                    title
                    handle
                  }
                }
              }
            }
          }
    """

    _cart_query = f"""
    query EngagePilotCartGet(
      $cartId: ID!
    ) {{
      cart(id: $cartId) {{
{_cart_fields}
      }}
    }}
    """

    _cart_lines_add_mutation = f"""
    mutation EngagePilotCartLinesAdd(
      $cartId: ID!,
      $lines: [CartLineInput!]!
    ) {{
      cartLinesAdd(
        cartId: $cartId,
        lines: $lines
      ) {{
        cart {{
{_cart_fields}
        }}

        userErrors {{
          field
          message
          code
        }}
      }}
    }}
    """

    _cart_create_mutation = f"""
    mutation EngagePilotCartCreate(
      $input: CartInput!
    ) {{
      cartCreate(
        input: $input
      ) {{
        cart {{
{_cart_fields}
        }}

        userErrors {{
          field
          message
          code
        }}
      }}
    }}
    """

    _cart_lines_remove_mutation = f"""
    mutation EngagePilotCartLinesRemove(
      $cartId: ID!,
      $lineIds: [ID!]!
    ) {{
      cartLinesRemove(
        cartId: $cartId,
        lineIds: $lineIds
      ) {{
        cart {{
{_cart_fields}
        }}

        userErrors {{
          field
          message
          code
        }}
      }}
    }}
    """

    _cart_lines_update_mutation = f"""
    mutation EngagePilotCartLinesUpdate(
      $cartId: ID!,
      $lines: [CartLineUpdateInput!]!
    ) {{
      cartLinesUpdate(
        cartId: $cartId,
        lines: $lines
      ) {{
        cart {{
{_cart_fields}
        }}

        userErrors {{
          field
          message
          code
        }}
      }}
    }}
    """

    _products_search_query = """
    query EngagePilotProductsSearch(
      $query: String!,
      $first: Int!,
      $after: String,
      $productFilters: [ProductFilter!]
    ) {
      search(
        query: $query,
        first: $first,
        after: $after,
        types: [PRODUCT],
        prefix: LAST,
        productFilters: $productFilters
      ) {
        totalCount

        pageInfo {
          hasNextPage
          hasPreviousPage
          startCursor
          endCursor
        }

        nodes {
          ... on Product {
            id
            handle
            title
            description(truncateAt: 300)
            availableForSale
            vendor
            productType
            onlineStoreUrl

            featuredImage {
              url
              altText
              width
              height
            }

            priceRange {
              minVariantPrice {
                amount
                currencyCode
              }

              maxVariantPrice {
                amount
                currencyCode
              }
            }

            variants(first: 10) {
              nodes {
                id
                title
                sku
                availableForSale

                price {
                  amount
                  currencyCode
                }

                compareAtPrice {
                  amount
                  currencyCode
                }

                image {
                  url
                  altText
                }

                selectedOptions {
                  name
                  value
                }
              }
            }
          }
        }
      }
    }
    """

    _products_list_query = """
    query EngagePilotProductsList(
      $query: String,
      $first: Int!,
      $after: String
    ) {
      products(
        query: $query,
        first: $first,
        after: $after,
        sortKey: TITLE
      ) {
        pageInfo {
          hasNextPage
          hasPreviousPage
          startCursor
          endCursor
        }

        nodes {
          id
          handle
          title
          description(truncateAt: 300)
          availableForSale
          vendor
          productType
          onlineStoreUrl

          featuredImage {
            url
            altText
            width
            height
          }

          priceRange {
            minVariantPrice {
              amount
              currencyCode
            }

            maxVariantPrice {
              amount
              currencyCode
            }
          }

          variants(first: 10) {
            nodes {
              id
              title
              sku
              availableForSale

              price {
                amount
                currencyCode
              }

              compareAtPrice {
                amount
                currencyCode
              }

              image {
                url
                altText
              }

              selectedOptions {
                name
                value
              }
            }
          }
        }
      }
    }
    """

    _catalog_reference_query = """
    query EngagePilotCatalogReference(
      $id: ID!
    ) {
      node(id: $id) {
        __typename

        ... on ProductVariant {
          id
          title
          sku
          availableForSale

          selectedOptions {
            name
            value
          }

          product {
            id
            title
            handle
          }
        }

        ... on Product {
          id
          title
          handle
          availableForSale

          variants(first: 100) {
            nodes {
              id
              title
              sku
              availableForSale

              selectedOptions {
                name
                value
              }
            }
          }
        }
      }
    }
    """

    _inventory_check_query = """
    query EngagePilotInventoryCheck(
      $id: ID!
    ) {
      node(id: $id) {
        __typename

        ... on ProductVariant {
          id
          title
          sku
          availableForSale
          currentlyNotInStock
          quantityAvailable

          product {
            id
            title
            handle
          }
        }
      }
    }
    """

    @staticmethod
    def get_shop_domain(
        credentials: dict[str, str],
    ) -> str:
        """Return and validate the Shopify domain."""

        shop_domain = credentials.get(
            "shop_domain",
            "",
        ).strip().lower()

        if not shop_domain:
            raise ConnectorConfigurationError(
                "Shopify shop_domain credential is required."
            )

        if not SHOPIFY_DOMAIN_PATTERN.fullmatch(
            shop_domain
        ):
            raise ConnectorConfigurationError(
                "Shopify shop_domain must use the "
                "store-name.myshopify.com format."
            )

        return shop_domain

    @staticmethod
    def get_admin_access_token(
        credentials: dict[str, str],
    ) -> str:
        """Return the Shopify Admin API access token."""

        access_token = credentials.get(
            "access_token",
            "",
        ).strip()

        if not access_token:
            raise ConnectorConfigurationError(
                "Shopify access_token credential is required."
            )

        return access_token

    @staticmethod
    def get_storefront_access_token(
        credentials: dict[str, str],
    ) -> str:
        """Return the Shopify Storefront API token."""

        storefront_access_token = credentials.get(
            "storefront_access_token",
            "",
        ).strip()

        if not storefront_access_token:
            raise ConnectorConfigurationError(
                "Shopify storefront_access_token "
                "credential is required."
            )

        return storefront_access_token

    @staticmethod
    def extract_graphql_error_message(
        errors: Any,
        *,
        default_message: str,
    ) -> str:
        """Extract safe messages from GraphQL errors."""

        if not isinstance(errors, list):
            return default_message

        messages: list[str] = []

        for error in errors[:3]:
            if not isinstance(error, dict):
                continue

            message = error.get("message")

            if isinstance(message, str) and message.strip():
                messages.append(
                    message.strip()
                )

        return "; ".join(messages) or default_message

    @staticmethod
    async def perform_graphql_request(
        *,
        endpoint: str,
        headers: dict[str, str],
        request_payload: dict[str, Any],
        service_name: str,
    ) -> dict[str, Any]:
        """Send a GraphQL request and return validated JSON."""

        try:
            async with httpx.AsyncClient(
                timeout=httpx.Timeout(
                    settings.connector_request_timeout_seconds
                ),
                follow_redirects=False,
            ) as client:
                response = await client.post(
                    endpoint,
                    headers=headers,
                    json=request_payload,
                )

        except (
            httpx.ConnectError,
            httpx.ConnectTimeout,
            httpx.ReadTimeout,
            httpx.NetworkError,
        ) as exc:
            raise ConnectorNetworkError(
                f"{service_name} could not be reached."
            ) from exc

        if response.status_code in {
            401,
            403,
        }:
            raise ConnectorAuthenticationError(
                f"{service_name} rejected the supplied credentials."
            )

        if response.status_code != 200:
            raise ConnectorRemoteError(
                f"{service_name} returned an unexpected "
                f"HTTP status: {response.status_code}."
            )

        try:
            response_payload: Any = response.json()

        except ValueError as exc:
            raise ConnectorRemoteError(
                f"{service_name} returned invalid JSON."
            ) from exc

        if not isinstance(response_payload, dict):
            raise ConnectorRemoteError(
                f"{service_name} returned an invalid response."
            )

        return response_payload

    @staticmethod
    def get_storefront_endpoint(
        shop_domain: str,
    ) -> str:
        """Return the Shopify Storefront GraphQL endpoint."""

        return (
            f"https://{shop_domain}/api/"
            f"{settings.shopify_api_version}/graphql.json"
        )

    async def verify(
        self,
        *,
        connection: ConnectedSystem,
        credentials: dict[str, str],
    ) -> ConnectorVerificationResult:
        """Verify Shopify Admin API credentials."""

        access_token = self.get_admin_access_token(
            credentials
        )

        shop_domain = self.get_shop_domain(
            credentials
        )

        endpoint = (
            f"https://{shop_domain}/admin/api/"
            f"{settings.shopify_api_version}/graphql.json"
        )

        headers = {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "X-Shopify-Access-Token": access_token,
        }

        response_payload = await self.perform_graphql_request(
            endpoint=endpoint,
            headers=headers,
            request_payload={
                "query": self._verification_query,
            },
            service_name="Shopify Admin API",
        )

        graphql_errors = response_payload.get(
            "errors"
        )

        if graphql_errors:
            raise ConnectorRemoteError(
                self.extract_graphql_error_message(
                    graphql_errors,
                    default_message=(
                        "Shopify verification returned errors."
                    ),
                )
            )

        data = response_payload.get("data")

        if not isinstance(data, dict):
            raise ConnectorRemoteError(
                "Shopify response did not include data."
            )

        shop = data.get("shop")

        if not isinstance(shop, dict):
            raise ConnectorRemoteError(
                "Shopify shop information was not returned."
            )

        shop_id = shop.get("id")
        shop_name = shop.get("name")

        verified_domain = shop.get(
            "myshopifyDomain"
        )

        if not isinstance(verified_domain, str):
            raise ConnectorRemoteError(
                "Shopify did not return a valid shop domain."
            )

        if verified_domain.lower() != shop_domain:
            raise ConnectorRemoteError(
                "The verified Shopify domain does not match "
                "the configured domain."
            )

        return ConnectorVerificationResult(
            external_identifier=verified_domain,
            display_name=(
                shop_name
                if isinstance(shop_name, str)
                else connection.name
            ),
            message=(
                "Shopify connection verified successfully."
            ),
            metadata={
                "shop_id": (
                    shop_id
                    if isinstance(shop_id, str)
                    else None
                ),
                "shop_domain": verified_domain,
                "api_version": settings.shopify_api_version,
            },
        )

    @staticmethod
    def _storefront_headers(
        storefront_access_token: str,
    ) -> dict[str, str]:
        """Return Shopify Storefront API headers."""

        return {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "X-Shopify-Storefront-Access-Token": (
                storefront_access_token
            ),
        }

    @staticmethod
    def _normalize_cart_money(
        value: Any,
    ) -> dict[str, str | None]:
        """Normalize a Storefront MoneyV2 value."""

        if not isinstance(value, dict):
            return {
                "amount": None,
                "currency": None,
            }

        amount = value.get("amount")
        currency = value.get("currencyCode")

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
    def normalize_shopify_cart(
        cls,
        cart: dict[str, Any],
    ) -> dict[str, Any]:
        """Convert a Shopify Storefront cart into common format."""

        cart_id = cart.get("id")

        if (
            not isinstance(cart_id, str)
            or not cart_id.strip()
        ):
            raise ConnectorRemoteError(
                "Shopify did not return a valid cart ID."
            )

        raw_total_quantity = cart.get(
            "totalQuantity",
            0,
        )

        total_quantity = (
            raw_total_quantity
            if isinstance(raw_total_quantity, int)
            and not isinstance(raw_total_quantity, bool)
            and raw_total_quantity >= 0
            else 0
        )

        cost = cart.get("cost")

        if not isinstance(cost, dict):
            cost = {}

        subtotal_money = cls._normalize_cart_money(
            cost.get("subtotalAmount")
        )

        total_money = cls._normalize_cart_money(
            cost.get("totalAmount")
        )

        lines_connection = cart.get("lines")

        if not isinstance(lines_connection, dict):
            lines_connection = {}

        raw_lines = lines_connection.get(
            "nodes",
            [],
        )

        if not isinstance(raw_lines, list):
            raise ConnectorRemoteError(
                "Shopify returned invalid cart lines."
            )

        page_info = lines_connection.get(
            "pageInfo"
        )

        if not isinstance(page_info, dict):
            page_info = {}

        normalized_lines: list[
            dict[str, Any]
        ] = []

        for raw_line in raw_lines:
            if not isinstance(raw_line, dict):
                continue

            line_id = raw_line.get("id")

            if (
                not isinstance(line_id, str)
                or not line_id.strip()
            ):
                continue

            quantity = raw_line.get(
                "quantity",
                0,
            )

            if (
                not isinstance(quantity, int)
                or isinstance(quantity, bool)
                or quantity < 0
            ):
                quantity = 0

            merchandise = raw_line.get(
                "merchandise"
            )

            if not isinstance(
                merchandise,
                dict,
            ):
                merchandise = {}

            product = merchandise.get(
                "product"
            )

            if not isinstance(product, dict):
                product = {}

            line_type = raw_line.get(
                "__typename"
            )

            instructions = raw_line.get(
                "instructions"
            )

            if not isinstance(
                instructions,
                dict,
            ):
                instructions = {}

            can_remove = (
                line_type == "CartLine"
                and instructions.get(
                    "canRemove"
                )
                is True
            )

            can_update_quantity = (
                line_type == "CartLine"
                and instructions.get(
                    "canUpdateQuantity"
                )
                is True
            )

            line_cost = raw_line.get("cost")

            if not isinstance(line_cost, dict):
                line_cost = {}

            unit_price = cls._normalize_cart_money(
                line_cost.get(
                    "amountPerQuantity"
                )
            )

            line_total = cls._normalize_cart_money(
                line_cost.get(
                    "totalAmount"
                )
            )

            variant_title = merchandise.get(
                "title"
            )

            if (
                isinstance(variant_title, str)
                and variant_title.casefold()
                == "default title"
            ):
                variant_title = None

            normalized_lines.append(
                {
                    "line_id": line_id.strip(),
                    "quantity": quantity,
                    "merchandise_id": merchandise.get(
                        "id"
                    ),
                    "product_id": product.get(
                        "id"
                    ),
                    "product_title": product.get(
                        "title"
                    ),
                    "product_handle": product.get(
                        "handle"
                    ),
                    "variant_title": variant_title,
                    "sku": merchandise.get(
                        "sku"
                    ),
                    "unit_price": unit_price.get(
                        "amount"
                    ),
                    "line_total": line_total.get(
                        "amount"
                    ),
                    "currency": (
                        line_total.get(
                            "currency"
                        )
                        or unit_price.get(
                            "currency"
                        )
                    ),
                    "line_type": line_type,
                    "can_remove": can_remove,
                    "can_update_quantity": (
                        can_update_quantity
                    ),
                }
            )

        checkout_url = cart.get(
            "checkoutUrl"
        )

        return {
            "cart_id": cart_id.strip(),
            "total_quantity": total_quantity,
            "checkout_url": (
                checkout_url
                if isinstance(
                    checkout_url,
                    str,
                )
                else None
            ),
            "subtotal_amount": (
                subtotal_money.get(
                    "amount"
                )
            ),
            "total_amount": (
                total_money.get(
                    "amount"
                )
            ),
            "currency": (
                total_money.get(
                    "currency"
                )
                or subtotal_money.get(
                    "currency"
                )
            ),
            "lines": normalized_lines,
            "line_count": len(
                normalized_lines
            ),
            "has_more_lines": (
                page_info.get(
                    "hasNextPage"
                )
                is True
            ),
        }

    async def _perform_storefront_cart_operation(
        self,
        *,
        credentials: dict[str, str],
        query: str,
        variables: dict[str, Any],
        operation_key: str | None,
    ) -> dict[str, Any]:
        """Execute and normalize a Storefront cart operation."""

        shop_domain = self.get_shop_domain(
            credentials
        )

        storefront_access_token = (
            self.get_storefront_access_token(
                credentials
            )
        )

        response_payload = await self.perform_graphql_request(
            endpoint=self.get_storefront_endpoint(
                shop_domain
            ),
            headers=self._storefront_headers(
                storefront_access_token
            ),
            request_payload={
                "query": query,
                "variables": variables,
            },
            service_name="Shopify Storefront API",
        )

        graphql_errors = response_payload.get(
            "errors"
        )

        if graphql_errors:
            raise ConnectorRemoteError(
                self.extract_graphql_error_message(
                    graphql_errors,
                    default_message=(
                        "Shopify cart operation returned errors."
                    ),
                )
            )

        data = response_payload.get("data")

        if not isinstance(data, dict):
            raise ConnectorRemoteError(
                "Shopify cart response did not include data."
            )

        if operation_key is None:
            cart = data.get("cart")

            if cart is None:
                raise ConnectorInputError(
                    "The Shopify cart no longer exists "
                    "or has expired."
                )

            if not isinstance(cart, dict):
                raise ConnectorRemoteError(
                    "Shopify returned an invalid cart."
                )

            return self.normalize_shopify_cart(
                cart
            )

        operation_result = data.get(
            operation_key
        )

        if not isinstance(
            operation_result,
            dict,
        ):
            raise ConnectorRemoteError(
                "Shopify cart mutation result was not returned."
            )

        user_errors = operation_result.get(
            "userErrors",
            [],
        )

        if user_errors:
            raise ConnectorInputError(
                self.extract_graphql_error_message(
                    user_errors,
                    default_message=(
                        "Shopify rejected the cart operation."
                    ),
                )
            )

        cart = operation_result.get("cart")

        if cart is None:
            raise ConnectorInputError(
                "The Shopify cart no longer exists "
                "or has expired."
            )

        if not isinstance(cart, dict):
            raise ConnectorRemoteError(
                "Shopify did not return the updated cart."
            )

        return self.normalize_shopify_cart(
            cart
        )

    async def get_cart(
        self,
        *,
        connection: ConnectedSystem,
        credentials: dict[str, str],
        input_payload: dict[str, Any],
        connector_configuration: dict[str, Any],
    ) -> ConnectorActionResult:
        """Read a Shopify Storefront cart."""

        del connection
        del connector_configuration

        cart_id = input_payload.get(
            "cart_id"
        )

        if (
            not isinstance(cart_id, str)
            or not cart_id.strip()
        ):
            raise ConnectorInputError(
                "A valid cart_id is required."
            )

        normalized_cart = (
            await self._perform_storefront_cart_operation(
                credentials=credentials,
                query=self._cart_query,
                variables={
                    "cartId": cart_id.strip(),
                },
                operation_key=None,
            )
        )

        return ConnectorActionResult(
            message=(
                "Shopify cart retrieved successfully."
            ),
            output_payload={
                "cart_id": normalized_cart[
                    "cart_id"
                ],
                "cart": normalized_cart,
                **normalized_cart,
            },
        )

    async def prepare_checkout(
        self,
        *,
        connection: ConnectedSystem,
        credentials: dict[str, str],
        input_payload: dict[str, Any],
        connector_configuration: dict[str, Any],
    ) -> ConnectorActionResult:
        """Prepare a secure Shopify hosted-checkout handoff."""

        del connector_configuration

        cart_id = input_payload.get("cart_id")
        expected_lines = input_payload.get("expected_lines")

        if not isinstance(cart_id, str) or not cart_id.strip():
            raise ConnectorInputError("A valid cart_id is required.")

        if not isinstance(expected_lines, list) or not expected_lines:
            raise ConnectorInputError(
                "A trusted non-empty cart snapshot is required."
            )

        expected_quantities: dict[str, int] = {}
        for expected_line in expected_lines:
            if not isinstance(expected_line, dict):
                raise ConnectorInputError("The trusted cart snapshot is invalid.")
            line_id = expected_line.get("line_id")
            quantity = expected_line.get("quantity")
            if (
                not isinstance(line_id, str)
                or not line_id.strip()
                or not isinstance(quantity, int)
                or isinstance(quantity, bool)
                or quantity < 1
            ):
                raise ConnectorInputError("The trusted cart snapshot is invalid.")
            normalized_line_id = line_id.strip()
            if normalized_line_id in expected_quantities:
                raise ConnectorInputError(
                    "The trusted cart snapshot contains duplicate lines."
                )
            expected_quantities[normalized_line_id] = quantity

        current_result = await self.get_cart(
            connection=connection,
            credentials=credentials,
            input_payload={"cart_id": cart_id.strip()},
            connector_configuration={},
        )
        current_cart = current_result.output_payload.get("cart")

        if not isinstance(current_cart, dict):
            raise ConnectorRemoteError(
                "Shopify cart could not be verified before checkout."
            )

        if current_cart.get("has_more_lines") is True:
            raise ConnectorInputError(
                "This cart contains too many lines to prepare checkout safely."
            )

        current_lines = current_cart.get("lines", [])
        if not isinstance(current_lines, list):
            raise ConnectorRemoteError("Shopify returned invalid cart lines.")

        current_quantities: dict[str, int] = {}
        for current_line in current_lines:
            if not isinstance(current_line, dict):
                continue
            line_id = current_line.get("line_id")
            quantity = current_line.get("quantity")
            if (
                isinstance(line_id, str)
                and line_id.strip()
                and isinstance(quantity, int)
                and not isinstance(quantity, bool)
                and quantity >= 1
            ):
                current_quantities[line_id.strip()] = quantity

        if not current_quantities:
            raise ConnectorInputError("The cart is empty.")

        if current_quantities != expected_quantities:
            raise ConnectorInputError(
                "Cart contents changed after checkout confirmation was requested. "
                "Please review the cart and confirm checkout again."
            )

        checkout_url = current_cart.get("checkout_url")
        if not isinstance(checkout_url, str) or not checkout_url.strip():
            raise ConnectorRemoteError("Shopify did not return a checkout URL.")

        try:
            parsed_checkout_url = httpx.URL(checkout_url.strip())
        except Exception as exc:
            raise ConnectorRemoteError(
                "Shopify returned an invalid checkout URL."
            ) from exc

        if parsed_checkout_url.scheme != "https" or not parsed_checkout_url.host:
            raise ConnectorRemoteError("Shopify returned an unsafe checkout URL.")

        return ConnectorActionResult(
            message="Shopify checkout handoff prepared successfully.",
            output_payload={
                "cart_id": current_cart["cart_id"],
                "checkout_url": checkout_url.strip(),
                "checkout_ready": True,
                "handoff_type": "hosted_checkout",
                "payment_collected_by_agent": False,
                "order_placed_by_agent": False,
                "cart": current_cart,
                **current_cart,
            },
        )

    async def remove_cart_item(
        self,
        *,
        connection: ConnectedSystem,
        credentials: dict[str, str],
        input_payload: dict[str, Any],
        connector_configuration: dict[str, Any],
    ) -> ConnectorActionResult:
        """Remove one trusted Shopify cart line."""

        del connection
        del connector_configuration

        cart_id = input_payload.get(
            "cart_id"
        )

        line_id = input_payload.get(
            "line_id"
        )

        if (
            not isinstance(cart_id, str)
            or not cart_id.strip()
        ):
            raise ConnectorInputError(
                "A valid cart_id is required."
            )

        if (
            not isinstance(line_id, str)
            or not line_id.strip()
        ):
            raise ConnectorInputError(
                "A trusted Shopify cart line ID is required."
            )

        normalized_cart = (
            await self._perform_storefront_cart_operation(
                credentials=credentials,
                query=(
                    self._cart_lines_remove_mutation
                ),
                variables={
                    "cartId": cart_id.strip(),
                    "lineIds": [
                        line_id.strip()
                    ],
                },
                operation_key="cartLinesRemove",
            )
        )

        remaining_lines = normalized_cart.get(
            "lines",
            [],
        )

        if (
            isinstance(remaining_lines, list)
            and any(
                isinstance(line, dict)
                and line.get("line_id")
                == line_id.strip()
                for line in remaining_lines
            )
        ):
            raise ConnectorRemoteError(
                "Shopify returned the cart line after the "
                "remove mutation, so removal could not be verified."
            )

        return ConnectorActionResult(
            message=(
                "Item removed from the Shopify cart successfully."
            ),
            output_payload={
                "cart_id": normalized_cart[
                    "cart_id"
                ],
                "removed_line_id": (
                    line_id.strip()
                ),
                "cart": normalized_cart,
                **normalized_cart,
            },
        )

    async def update_cart_item_quantity(
        self,
        *,
        connection: ConnectedSystem,
        credentials: dict[str, str],
        input_payload: dict[str, Any],
        connector_configuration: dict[str, Any],
    ) -> ConnectorActionResult:
        """Update one trusted Shopify cart-line quantity."""

        del connection
        del connector_configuration

        cart_id = input_payload.get(
            "cart_id"
        )

        line_id = input_payload.get(
            "line_id"
        )

        quantity = input_payload.get(
            "quantity"
        )

        if (
            not isinstance(cart_id, str)
            or not cart_id.strip()
        ):
            raise ConnectorInputError(
                "A valid cart_id is required."
            )

        if (
            not isinstance(line_id, str)
            or not line_id.strip()
        ):
            raise ConnectorInputError(
                "A trusted Shopify cart line ID is required."
            )

        if (
            not isinstance(quantity, int)
            or isinstance(quantity, bool)
            or quantity < 1
        ):
            raise ConnectorInputError(
                "Quantity must be a positive integer."
            )

        normalized_cart = (
            await self._perform_storefront_cart_operation(
                credentials=credentials,
                query=(
                    self._cart_lines_update_mutation
                ),
                variables={
                    "cartId": cart_id.strip(),
                    "lines": [
                        {
                            "id": line_id.strip(),
                            "quantity": quantity,
                        }
                    ],
                },
                operation_key="cartLinesUpdate",
            )
        )

        updated_lines = normalized_cart.get(
            "lines",
            [],
        )

        updated_line = None

        if isinstance(updated_lines, list):
            for line in updated_lines:
                if (
                    isinstance(line, dict)
                    and line.get("line_id")
                    == line_id.strip()
                ):
                    updated_line = line
                    break

        if updated_line is None:
            raise ConnectorRemoteError(
                "Shopify did not return the updated cart line."
            )

        actual_quantity = updated_line.get(
            "quantity"
        )

        if actual_quantity != quantity:
            raise ConnectorInputError(
                "Shopify could not set the requested cart "
                "quantity. Available stock or product quantity "
                "rules may limit this item."
            )

        return ConnectorActionResult(
            message=(
                "Shopify cart quantity updated successfully."
            ),
            output_payload={
                "cart_id": normalized_cart[
                    "cart_id"
                ],
                "updated_line_id": (
                    line_id.strip()
                ),
                "updated_quantity": quantity,
                "cart": normalized_cart,
                **normalized_cart,
            },
        )

    async def clear_cart(
        self,
        *,
        connection: ConnectedSystem,
        credentials: dict[str, str],
        input_payload: dict[str, Any],
        connector_configuration: dict[str, Any],
    ) -> ConnectorActionResult:
        """
        Clear a confirmed Shopify cart.

        A live snapshot is compared with the pre-confirmation line IDs.
        If the cart changed while confirmation was pending, the action
        is rejected so newly added items are never cleared silently.
        """

        del connector_configuration

        cart_id = input_payload.get(
            "cart_id"
        )

        expected_line_ids = input_payload.get(
            "expected_line_ids"
        )

        if (
            not isinstance(cart_id, str)
            or not cart_id.strip()
        ):
            raise ConnectorInputError(
                "A valid cart_id is required."
            )

        if not isinstance(
            expected_line_ids,
            list,
        ):
            raise ConnectorInputError(
                "A trusted cart snapshot is required."
            )

        normalized_expected_ids = [
            line_id.strip()
            for line_id in expected_line_ids
            if (
                isinstance(line_id, str)
                and line_id.strip()
            )
        ]

        current_result = await self.get_cart(
            connection=connection,
            credentials=credentials,
            input_payload={
                "cart_id": cart_id.strip(),
            },
            connector_configuration={},
        )

        current_cart = (
            current_result.output_payload.get(
                "cart"
            )
        )

        if not isinstance(current_cart, dict):
            raise ConnectorRemoteError(
                "Shopify cart snapshot could not be verified."
            )

        if current_cart.get(
            "has_more_lines"
        ) is True:
            raise ConnectorInputError(
                "This cart contains too many lines to clear safely "
                "in one operation."
            )

        current_lines = current_cart.get(
            "lines",
            [],
        )

        if not isinstance(current_lines, list):
            raise ConnectorRemoteError(
                "Shopify returned invalid cart lines."
            )

        current_line_ids = [
            line.get("line_id")
            for line in current_lines
            if (
                isinstance(line, dict)
                and isinstance(
                    line.get("line_id"),
                    str,
                )
            )
        ]

        if sorted(current_line_ids) != sorted(
            normalized_expected_ids
        ):
            raise ConnectorInputError(
                "Cart contents changed after confirmation was "
                "requested. Please review the cart and confirm "
                "the clear action again."
            )

        if not current_line_ids:
            return ConnectorActionResult(
                message=(
                    "The Shopify cart is already empty."
                ),
                output_payload={
                    "cart_id": current_cart[
                        "cart_id"
                    ],
                    "cart": current_cart,
                    **current_cart,
                    "cleared_line_count": 0,
                },
            )

        non_removable = [
            line
            for line in current_lines
            if (
                isinstance(line, dict)
                and line.get(
                    "can_remove"
                )
                is False
            )
        ]

        if non_removable:
            raise ConnectorInputError(
                "One or more cart lines cannot currently "
                "be removed."
            )

        normalized_cart = (
            await self._perform_storefront_cart_operation(
                credentials=credentials,
                query=(
                    self._cart_lines_remove_mutation
                ),
                variables={
                    "cartId": cart_id.strip(),
                    "lineIds": current_line_ids,
                },
                operation_key="cartLinesRemove",
            )
        )

        if normalized_cart.get(
            "line_count"
        ) != 0:
            raise ConnectorRemoteError(
                "Shopify did not return an empty cart after "
                "the clear mutation."
            )

        return ConnectorActionResult(
            message=(
                "Shopify cart cleared successfully."
            ),
            output_payload={
                "cart_id": normalized_cart[
                    "cart_id"
                ],
                "cleared_line_count": len(
                    current_line_ids
                ),
                "cart": normalized_cart,
                **normalized_cart,
            },
        )

    async def add_cart_item(
        self,
        *,
        connection: ConnectedSystem,
        credentials: dict[str, str],
        input_payload: dict[str, Any],
        connector_configuration: dict[str, Any],
    ) -> ConnectorActionResult:
        """
        Add an item through Shopify Storefront Cart API.

        If cart_id is missing, create a new cart with the line.
        If cart_id exists, add the line to that cart.
        """

        shop_domain = self.get_shop_domain(
            credentials
        )

        storefront_access_token = (
            self.get_storefront_access_token(
                credentials
            )
        )

        raw_cart_id = input_payload.get("cart_id")
        item_id = input_payload.get("item_id")
        quantity = input_payload.get("quantity")

        cart_id = (
            raw_cart_id.strip()
            if isinstance(raw_cart_id, str)
            and raw_cart_id.strip()
            else None
        )

        if (
            not isinstance(item_id, str)
            or not item_id.strip()
        ):
            raise ConnectorInputError(
                "A valid item_id is required."
            )

        if (
            not isinstance(quantity, int)
            or isinstance(quantity, bool)
            or quantity < 1
        ):
            raise ConnectorInputError(
                "Quantity must be a positive integer."
            )

        requested_item_reference = item_id.strip()

        resolved_item_id, resolution = (
            await self.resolve_inventory_item_id(
                connection=connection,
                credentials=credentials,
                connector_configuration=(
                    connector_configuration
                ),
                item_reference=requested_item_reference,
            )
        )

        headers = {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "X-Shopify-Storefront-Access-Token": (
                storefront_access_token
            ),
        }

        lines = [
            {
                "merchandiseId": resolved_item_id,
                "quantity": quantity,
            }
        ]

        if cart_id is None:
            operation_key = "cartCreate"
            request_payload = {
                "query": self._cart_create_mutation,
                "variables": {
                    "input": {
                        "lines": lines,
                    }
                },
            }
            cart_created = True
        else:
            operation_key = "cartLinesAdd"
            request_payload = {
                "query": self._cart_lines_add_mutation,
                "variables": {
                    "cartId": cart_id,
                    "lines": lines,
                },
            }
            cart_created = False

        response_payload = await self.perform_graphql_request(
            endpoint=self.get_storefront_endpoint(
                shop_domain
            ),
            headers=headers,
            request_payload=request_payload,
            service_name="Shopify Storefront API",
        )

        graphql_errors = response_payload.get(
            "errors"
        )

        if graphql_errors:
            raise ConnectorRemoteError(
                self.extract_graphql_error_message(
                    graphql_errors,
                    default_message=(
                        "Shopify cart operation returned errors."
                    ),
                )
            )

        data = response_payload.get("data")

        if not isinstance(data, dict):
            raise ConnectorRemoteError(
                "Shopify response did not include data."
            )

        operation_result = data.get(
            operation_key
        )

        if not isinstance(operation_result, dict):
            raise ConnectorRemoteError(
                "Shopify cart result was not returned."
            )

        user_errors = operation_result.get(
            "userErrors",
            [],
        )

        if user_errors:
            raise ConnectorRemoteError(
                self.extract_graphql_error_message(
                    user_errors,
                    default_message=(
                        "Shopify rejected the cart operation."
                    ),
                )
            )

        cart = operation_result.get("cart")

        if not isinstance(cart, dict):
            raise ConnectorRemoteError(
                "Shopify did not return the updated cart."
            )

        normalized_cart = self.normalize_shopify_cart(
            cart
        )

        return ConnectorActionResult(
            message=(
                "Item added to the Shopify cart successfully."
            ),
            output_payload={
                "cart": normalized_cart,
                "cart_id": normalized_cart["cart_id"],
                "checkout_url": normalized_cart[
                    "checkout_url"
                ],
                "cart_created": cart_created,
                "item_id": resolved_item_id,
                "requested_item_reference": (
                    requested_item_reference
                ),
                "resolved_from_reference": (
                    resolution is not None
                ),
                "resolution": resolution,
                "quantity_added": quantity,
                **normalized_cart,
            },
        )

    @staticmethod
    def build_product_filters(
        input_payload: dict[str, Any],
    ) -> list[dict[str, Any]]:
        """Convert universal filters into Shopify filters."""

        product_filters: list[
            dict[str, Any]
        ] = []

        if input_payload.get(
            "available_only"
        ) is True:
            product_filters.append(
                {
                    "available": True,
                }
            )

        price_filter: dict[
            str,
            float,
        ] = {}

        minimum_price = input_payload.get(
            "min_price"
        )

        maximum_price = input_payload.get(
            "max_price"
        )

        if isinstance(
            minimum_price,
            (int, float),
        ) and not isinstance(
            minimum_price,
            bool,
        ):
            price_filter["min"] = float(
                minimum_price
            )

        if isinstance(
            maximum_price,
            (int, float),
        ) and not isinstance(
            maximum_price,
            bool,
        ):
            price_filter["max"] = float(
                maximum_price
            )

        if price_filter:
            product_filters.append(
                {
                    "price": price_filter,
                }
            )

        vendor = input_payload.get("vendor")

        if isinstance(vendor, str) and vendor:
            product_filters.append(
                {
                    "productVendor": vendor,
                }
            )

        product_type = input_payload.get(
            "product_type"
        )

        if (
            isinstance(product_type, str)
            and product_type
        ):
            product_filters.append(
                {
                    "productType": product_type,
                }
            )

        tag = input_payload.get("tag")

        if isinstance(tag, str) and tag:
            product_filters.append(
                {
                    "tag": tag,
                }
            )

        return product_filters

    @staticmethod
    def is_generic_product_listing_query(
        query: str,
    ) -> bool:
        """Return true when the query asks for the store catalogue."""

        normalized_query = re.sub(
            r"[^a-z0-9\s]+",
            " ",
            query.casefold(),
        )

        normalized_query = " ".join(
            normalized_query.split()
        )

        if not normalized_query:
            return False

        exact_listing_phrases = {
            "all products",
            "all available products",
            "available products",
            "available items",
            "all items",
            "product catalog",
            "product catalogue",
            "store catalog",
            "store catalogue",
            "store products",
            "show products",
            "list products",
            "show all products",
            "list all products",
            "show available products",
            "list available products",
            "show me products",
            "show me all products",
            "show me available products",
            "show me all available products",
        }

        if normalized_query in exact_listing_phrases:
            return True

        tokens = set(
            normalized_query.split()
        )

        listing_subjects = {
            "product",
            "products",
            "item",
            "items",
            "catalog",
            "catalogue",
        }

        allowed_listing_tokens = {
            "all",
            "available",
            "current",
            "display",
            "in",
            "item",
            "items",
            "list",
            "me",
            "our",
            "product",
            "products",
            "show",
            "some",
            "store",
            "the",
            "catalog",
            "catalogue",
        }

        return bool(
            tokens & listing_subjects
        ) and tokens.issubset(
            allowed_listing_tokens
        )

    @staticmethod
    def quote_shopify_search_value(
        value: str,
    ) -> str:
        """Safely quote a value for Shopify search syntax."""

        escaped_value = value.replace(
            "\\",
            "\\\\",
        ).replace(
            '"',
            '\\"',
        )

        return f'"{escaped_value}"'

    @classmethod
    def build_product_listing_query(
        cls,
        input_payload: dict[str, Any],
    ) -> str | None:
        """Build filters for Shopify's products catalogue query."""

        query_terms: list[str] = []

        if input_payload.get(
            "available_only"
        ) is True:
            query_terms.append(
                "available_for_sale:true"
            )

        minimum_price = input_payload.get(
            "min_price"
        )

        if isinstance(
            minimum_price,
            (int, float),
        ) and not isinstance(
            minimum_price,
            bool,
        ):
            query_terms.append(
                "variants.price:>="
                f"{minimum_price}"
            )

        maximum_price = input_payload.get(
            "max_price"
        )

        if isinstance(
            maximum_price,
            (int, float),
        ) and not isinstance(
            maximum_price,
            bool,
        ):
            query_terms.append(
                "variants.price:<="
                f"{maximum_price}"
            )

        vendor = input_payload.get(
            "vendor"
        )

        if isinstance(vendor, str) and vendor:
            query_terms.append(
                "vendor:"
                + cls.quote_shopify_search_value(
                    vendor
                )
            )

        product_type = input_payload.get(
            "product_type"
        )

        if (
            isinstance(product_type, str)
            and product_type
        ):
            query_terms.append(
                "product_type:"
                + cls.quote_shopify_search_value(
                    product_type
                )
            )

        tag = input_payload.get(
            "tag"
        )

        if isinstance(tag, str) and tag:
            query_terms.append(
                "tag:"
                + cls.quote_shopify_search_value(
                    tag
                )
            )

        if not query_terms:
            return None

        return " ".join(query_terms)

    @staticmethod
    def normalize_shopify_product(
        product: dict[str, Any],
    ) -> dict[str, Any]:
        """Convert a Shopify product into common format."""

        featured_image = product.get(
            "featuredImage"
        )

        normalized_image = None

        if isinstance(featured_image, dict):
            image_url = featured_image.get(
                "url"
            )

            if isinstance(image_url, str):
                normalized_image = {
                    "url": image_url,
                    "alt_text": featured_image.get(
                        "altText"
                    ),
                    "width": featured_image.get(
                        "width"
                    ),
                    "height": featured_image.get(
                        "height"
                    ),
                }

        price_range = product.get(
            "priceRange"
        )

        normalized_price = None

        if isinstance(price_range, dict):
            minimum_price = price_range.get(
                "minVariantPrice"
            )

            maximum_price = price_range.get(
                "maxVariantPrice"
            )

            if isinstance(minimum_price, dict):
                normalized_price = {
                    "minimum": minimum_price.get(
                        "amount"
                    ),
                    "maximum": (
                        maximum_price.get("amount")
                        if isinstance(
                            maximum_price,
                            dict,
                        )
                        else minimum_price.get("amount")
                    ),
                    "currency": minimum_price.get(
                        "currencyCode"
                    ),
                }

        variant_connection = product.get(
            "variants"
        )

        raw_variants: list[Any] = []

        if isinstance(
            variant_connection,
            dict,
        ):
            possible_variants = (
                variant_connection.get("nodes")
            )

            if isinstance(
                possible_variants,
                list,
            ):
                raw_variants = possible_variants

        normalized_variants: list[
            dict[str, Any]
        ] = []

        for variant in raw_variants:
            if not isinstance(variant, dict):
                continue

            variant_image = variant.get(
                "image"
            )

            normalized_variant_image = None

            if isinstance(variant_image, dict):
                variant_image_url = (
                    variant_image.get("url")
                )

                if isinstance(
                    variant_image_url,
                    str,
                ):
                    normalized_variant_image = {
                        "url": variant_image_url,
                        "alt_text": variant_image.get(
                            "altText"
                        ),
                    }

            normalized_variants.append(
                {
                    "external_id": variant.get("id"),
                    "title": variant.get("title"),
                    "sku": variant.get("sku"),
                    "available": variant.get(
                        "availableForSale",
                        False,
                    ),
                    "price": variant.get("price"),
                    "compare_at_price": variant.get(
                        "compareAtPrice"
                    ),
                    "image": normalized_variant_image,
                    "options": variant.get(
                        "selectedOptions",
                        [],
                    ),
                }
            )

        return {
            "external_id": product.get("id"),
            "title": product.get("title"),
            "description": product.get(
                "description"
            ),
            "handle": product.get("handle"),
            "vendor": product.get("vendor"),
            "product_type": product.get(
                "productType"
            ),
            "available": product.get(
                "availableForSale",
                False,
            ),
            "url": product.get(
                "onlineStoreUrl"
            ),
            "image": normalized_image,
            "price": normalized_price,
            "variants": normalized_variants,
        }

    async def search_products(
        self,
        *,
        connection: ConnectedSystem,
        credentials: dict[str, str],
        input_payload: dict[str, Any],
        connector_configuration: dict[str, Any],
    ) -> ConnectorActionResult:
        """Search one product or list the Shopify catalogue."""

        del connection
        del connector_configuration

        shop_domain = self.get_shop_domain(
            credentials
        )

        storefront_access_token = (
            self.get_storefront_access_token(
                credentials
            )
        )

        query = input_payload.get("query")
        limit = input_payload.get("limit")
        cursor = input_payload.get("cursor")

        if not isinstance(query, str) or not query:
            raise ConnectorInputError(
                "A valid product search query is required."
            )

        if (
            not isinstance(limit, int)
            or isinstance(limit, bool)
            or limit < 1
        ):
            raise ConnectorInputError(
                "A valid product search limit is required."
            )

        if (
            cursor is not None
            and not isinstance(cursor, str)
        ):
            raise ConnectorInputError(
                "Product search cursor must be a string."
            )

        headers = {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "X-Shopify-Storefront-Access-Token": (
                storefront_access_token
            ),
        }

        listing_mode = (
            self.is_generic_product_listing_query(
                query
            )
        )

        if listing_mode:
            request_query = self._products_list_query
            response_field = "products"
            request_variables = {
                "query": (
                    self.build_product_listing_query(
                        input_payload
                    )
                ),
                "first": limit,
                "after": cursor,
            }
            service_error_message = (
                "Shopify product listing returned errors."
            )
            missing_data_message = (
                "Shopify product listing response did not "
                "include data."
            )
            missing_result_message = (
                "Shopify product listing result was not "
                "returned."
            )

        else:
            request_query = self._products_search_query
            response_field = "search"
            request_variables = {
                "query": query,
                "first": limit,
                "after": cursor,
                "productFilters": (
                    self.build_product_filters(
                        input_payload
                    )
                ),
            }
            service_error_message = (
                "Shopify product search returned errors."
            )
            missing_data_message = (
                "Shopify search response did not include data."
            )
            missing_result_message = (
                "Shopify product search result was not returned."
            )

        response_payload = await self.perform_graphql_request(
            endpoint=self.get_storefront_endpoint(
                shop_domain
            ),
            headers=headers,
            request_payload={
                "query": request_query,
                "variables": request_variables,
            },
            service_name="Shopify Storefront API",
        )

        graphql_errors = response_payload.get(
            "errors"
        )

        if graphql_errors:
            raise ConnectorRemoteError(
                self.extract_graphql_error_message(
                    graphql_errors,
                    default_message=(
                        service_error_message
                    ),
                )
            )

        data = response_payload.get("data")

        if not isinstance(data, dict):
            raise ConnectorRemoteError(
                missing_data_message
            )

        product_result = data.get(
            response_field
        )

        if not isinstance(product_result, dict):
            raise ConnectorRemoteError(
                missing_result_message
            )

        raw_products = product_result.get(
            "nodes",
            [],
        )

        if not isinstance(raw_products, list):
            raise ConnectorRemoteError(
                "Shopify returned an invalid product list."
            )

        products = [
            self.normalize_shopify_product(product)
            for product in raw_products
            if isinstance(product, dict)
        ]

        raw_total_count = product_result.get(
            "totalCount"
        )

        total_count = (
            raw_total_count
            if isinstance(raw_total_count, int)
            else len(products)
        )

        page_info = product_result.get(
            "pageInfo"
        )

        if not isinstance(page_info, dict):
            page_info = {}

        result_mode = (
            "list"
            if listing_mode
            else "search"
        )

        return ConnectorActionResult(
            message=(
                f"Found {len(products)} product"
                f"{'' if len(products) == 1 else 's'}."
            ),
            output_payload={
                "mode": result_mode,
                "query": query,
                "products": products,
                "returned_count": len(products),
                "total_count": total_count,
                "has_more": page_info.get(
                    "hasNextPage",
                    False,
                ),
                "next_cursor": page_info.get(
                    "endCursor"
                ),
                "previous_cursor": page_info.get(
                    "startCursor"
                ),
            },
        )

    @staticmethod
    def is_shopify_variant_id(value: str) -> bool:
        """Return true when value is a Shopify ProductVariant GID."""

        normalized_value = value.strip()

        return (
            normalized_value.startswith(
                "gid://shopify/ProductVariant/"
            )
            and len(
                normalized_value.removeprefix(
                    "gid://shopify/ProductVariant/"
                )
            ) > 0
        )

    @staticmethod
    def is_shopify_product_id(value: str) -> bool:
        """Return true when value is a Shopify Product GID."""

        normalized_value = value.strip()

        return (
            normalized_value.startswith(
                "gid://shopify/Product/"
            )
            and len(
                normalized_value.removeprefix(
                    "gid://shopify/Product/"
                )
            ) > 0
        )

    @staticmethod
    def normalize_catalog_reference(value: str) -> str:
        """Normalize a human product or variant reference."""

        return " ".join(
            value.casefold().split()
        )

    @staticmethod
    def build_variant_resolution_metadata(
        *,
        product: dict[str, Any],
        variant: dict[str, Any],
    ) -> dict[str, Any]:
        """Build safe metadata describing a resolved catalogue item."""

        return {
            "product": {
                "external_id": product.get("external_id"),
                "title": product.get("title"),
                "handle": product.get("handle"),
            },
            "variant": {
                "external_id": variant.get("external_id"),
                "title": variant.get("title"),
                "sku": variant.get("sku"),
                "available": variant.get("available"),
                "options": variant.get("options", []),
            },
        }

    @classmethod
    def variant_reference_values(
        cls,
        *,
        product: dict[str, Any],
        variant: dict[str, Any],
    ) -> set[str]:
        """Return normalized values that may uniquely identify a variant."""

        product_title = str(product.get("title", ""))
        product_handle = str(product.get("handle", ""))
        variant_title = str(variant.get("title", ""))
        variant_sku = str(variant.get("sku", ""))
        external_id = str(variant.get("external_id", ""))

        options = variant.get("options", [])
        option_values: list[str] = []

        if isinstance(options, list):
            for option in options:
                if not isinstance(option, dict):
                    continue

                value = option.get("value")

                if isinstance(value, str) and value.strip():
                    option_values.append(value.strip())

        combined_options = " ".join(option_values)

        values = {
            external_id,
            variant_sku,
            variant_title,
            " ".join(
                part
                for part in [product_title, variant_title]
                if part
            ),
            " ".join(
                part
                for part in [product_handle, variant_title]
                if part
            ),
            combined_options,
            " ".join(
                part
                for part in [product_title, combined_options]
                if part
            ),
            " ".join(
                part
                for part in [product_handle, combined_options]
                if part
            ),
        }

        return {
            cls.normalize_catalog_reference(value)
            for value in values
            if value.strip()
        }

    @classmethod
    def format_variant_choices(
        cls,
        variants: list[dict[str, Any]],
    ) -> str:
        """Return a short safe list of variant choices for clarification."""

        choices: list[str] = []

        for variant in variants[:10]:
            title = str(variant.get("title", "")).strip()
            sku = str(variant.get("sku", "")).strip()

            options = variant.get("options", [])
            option_values: list[str] = []

            if isinstance(options, list):
                for option in options:
                    if not isinstance(option, dict):
                        continue

                    value = option.get("value")

                    if isinstance(value, str) and value.strip():
                        option_values.append(value.strip())

            label = ", ".join(option_values) or title

            if sku:
                label = f"{label} (SKU: {sku})" if label else f"SKU: {sku}"

            if label and label.casefold() != "default title":
                choices.append(label)

        return "; ".join(dict.fromkeys(choices))

    @classmethod
    def resolve_variant_id_from_products(
        cls,
        *,
        item_reference: str,
        products: list[dict[str, Any]],
    ) -> tuple[str, dict[str, Any]]:
        """Resolve exactly one Shopify variant from product-search data."""

        if not products:
            raise ConnectorInputError(
                "No Shopify product matched the requested item."
            )

        normalized_reference = cls.normalize_catalog_reference(
            item_reference
        )

        valid_products = [
            product
            for product in products
            if isinstance(product, dict)
        ]

        exact_variant_matches: list[
            tuple[dict[str, Any], dict[str, Any]]
        ] = []

        for product in valid_products:
            variants = product.get("variants", [])

            if not isinstance(variants, list):
                continue

            for variant in variants:
                if not isinstance(variant, dict):
                    continue

                external_id = variant.get("external_id")

                if (
                    not isinstance(external_id, str)
                    or not cls.is_shopify_variant_id(external_id)
                ):
                    continue

                if normalized_reference in cls.variant_reference_values(
                    product=product,
                    variant=variant,
                ):
                    exact_variant_matches.append((product, variant))

        if len(exact_variant_matches) == 1:
            selected_product, selected_variant = exact_variant_matches[0]

            return (
                selected_variant["external_id"],
                cls.build_variant_resolution_metadata(
                    product=selected_product,
                    variant=selected_variant,
                ),
            )

        if len(exact_variant_matches) > 1:
            raise ConnectorInputError(
                "Multiple Shopify variants matched this reference. "
                "Ask the customer to provide the exact size, color, "
                "SKU, or variant."
            )

        exact_products = [
            product
            for product in valid_products
            if normalized_reference
            in {
                cls.normalize_catalog_reference(
                    str(product.get("external_id", ""))
                ),
                cls.normalize_catalog_reference(
                    str(product.get("title", ""))
                ),
                cls.normalize_catalog_reference(
                    str(product.get("handle", ""))
                ),
            }
        ]

        candidate_products = exact_products or valid_products

        if len(candidate_products) != 1:
            candidate_titles = [
                str(product.get("title", "")).strip()
                for product in candidate_products[:5]
                if str(product.get("title", "")).strip()
            ]

            suffix = (
                " Matches: " + "; ".join(candidate_titles) + "."
                if candidate_titles
                else ""
            )

            raise ConnectorInputError(
                "Multiple Shopify products matched this name. "
                "Ask the customer to choose the exact product."
                + suffix
            )

        selected_product = candidate_products[0]
        raw_variants = selected_product.get("variants", [])

        if not isinstance(raw_variants, list):
            raw_variants = []

        valid_variants = [
            variant
            for variant in raw_variants
            if (
                isinstance(variant, dict)
                and isinstance(variant.get("external_id"), str)
                and cls.is_shopify_variant_id(variant["external_id"])
            )
        ]

        if not valid_variants:
            raise ConnectorInputError(
                "The matched Shopify product has no usable variant."
            )

        if len(valid_variants) == 1:
            selected_variant = valid_variants[0]

            return (
                selected_variant["external_id"],
                cls.build_variant_resolution_metadata(
                    product=selected_product,
                    variant=selected_variant,
                ),
            )

        default_variants = [
            variant
            for variant in valid_variants
            if cls.normalize_catalog_reference(
                str(variant.get("title", ""))
            )
            == "default title"
        ]

        if len(default_variants) == 1:
            selected_variant = default_variants[0]

            return (
                selected_variant["external_id"],
                cls.build_variant_resolution_metadata(
                    product=selected_product,
                    variant=selected_variant,
                ),
            )

        option_matches: list[dict[str, Any]] = []

        for variant in valid_variants:
            reference_values = cls.variant_reference_values(
                product=selected_product,
                variant=variant,
            )

            if any(
                value
                and value in normalized_reference
                for value in reference_values
                if value not in {
                    cls.normalize_catalog_reference(
                        str(selected_product.get("title", ""))
                    ),
                    cls.normalize_catalog_reference(
                        str(selected_product.get("handle", ""))
                    ),
                }
            ):
                option_matches.append(variant)

        if len(option_matches) == 1:
            selected_variant = option_matches[0]

            return (
                selected_variant["external_id"],
                cls.build_variant_resolution_metadata(
                    product=selected_product,
                    variant=selected_variant,
                ),
            )

        choices = cls.format_variant_choices(valid_variants)
        choice_message = (
            f" Available variants: {choices}."
            if choices
            else ""
        )

        raise ConnectorInputError(
            "This Shopify product has multiple variants. "
            "Ask the customer to specify the size, color, SKU, "
            "or exact variant."
            + choice_message
        )

    async def resolve_shopify_product_gid(
        self,
        *,
        credentials: dict[str, str],
        product_id: str,
    ) -> dict[str, Any]:
        """Load one Shopify Product GID and normalize its variants."""

        shop_domain = self.get_shop_domain(credentials)
        storefront_access_token = self.get_storefront_access_token(
            credentials
        )

        response_payload = await self.perform_graphql_request(
            endpoint=self.get_storefront_endpoint(shop_domain),
            headers={
                "Accept": "application/json",
                "Content-Type": "application/json",
                "X-Shopify-Storefront-Access-Token": (
                    storefront_access_token
                ),
            },
            request_payload={
                "query": self._catalog_reference_query,
                "variables": {"id": product_id},
            },
            service_name="Shopify Storefront API",
        )

        graphql_errors = response_payload.get("errors")

        if graphql_errors:
            raise ConnectorRemoteError(
                self.extract_graphql_error_message(
                    graphql_errors,
                    default_message=(
                        "Shopify catalogue reference lookup returned errors."
                    ),
                )
            )

        data = response_payload.get("data")

        if not isinstance(data, dict):
            raise ConnectorRemoteError(
                "Shopify catalogue reference response did not include data."
            )

        node = data.get("node")

        if node is None:
            raise ConnectorInputError(
                "The requested Shopify product was not found."
            )

        if not isinstance(node, dict) or node.get("__typename") != "Product":
            raise ConnectorInputError(
                "The supplied Shopify Product ID is invalid."
            )

        variant_connection = node.get("variants", {})
        raw_variants = (
            variant_connection.get("nodes", [])
            if isinstance(variant_connection, dict)
            else []
        )

        normalized_variants: list[dict[str, Any]] = []

        if isinstance(raw_variants, list):
            for variant in raw_variants:
                if not isinstance(variant, dict):
                    continue

                normalized_variants.append(
                    {
                        "external_id": variant.get("id"),
                        "title": variant.get("title"),
                        "sku": variant.get("sku"),
                        "available": variant.get(
                            "availableForSale",
                            False,
                        ),
                        "options": variant.get(
                            "selectedOptions",
                            [],
                        ),
                    }
                )

        return {
            "external_id": node.get("id"),
            "title": node.get("title"),
            "handle": node.get("handle"),
            "available": node.get("availableForSale", False),
            "variants": normalized_variants,
        }

    async def resolve_inventory_item_id(
        self,
        *,
        connection: ConnectedSystem,
        credentials: dict[str, str],
        connector_configuration: dict[str, Any],
        item_reference: str,
    ) -> tuple[str, dict[str, Any] | None]:
        """Resolve a variant GID from title, handle, SKU, variant, or GID."""

        normalized_reference = item_reference.strip()

        if self.is_shopify_variant_id(normalized_reference):
            return normalized_reference, None

        if self.is_shopify_product_id(normalized_reference):
            product = await self.resolve_shopify_product_gid(
                credentials=credentials,
                product_id=normalized_reference,
            )

            return self.resolve_variant_id_from_products(
                item_reference=normalized_reference,
                products=[product],
            )

        search_result = await self.search_products(
            connection=connection,
            credentials=credentials,
            input_payload={
                "query": normalized_reference,
                "limit": 20,
                "available_only": False,
                "min_price": None,
                "max_price": None,
                "vendor": None,
                "product_type": None,
                "tag": None,
            },
            connector_configuration=connector_configuration,
        )

        products = search_result.output_payload.get("products", [])

        if not isinstance(products, list):
            raise ConnectorRemoteError(
                "Shopify product resolution returned invalid data."
            )

        normalized_products = [
            product
            for product in products
            if isinstance(product, dict)
        ]

        return self.resolve_variant_id_from_products(
            item_reference=normalized_reference,
            products=normalized_products,
        )

    @staticmethod
    def resolve_inventory_status(
        *,
        available_for_sale: bool,
        currently_not_in_stock: bool,
        quantity_available: int | None,
    ) -> str:
        """Convert Shopify inventory values into a common status."""

        if currently_not_in_stock:
            return "backorder"

        if quantity_available is not None:
            if (
                quantity_available > 0
                and available_for_sale
            ):
                return "in_stock"

            return "out_of_stock"

        if not available_for_sale:
            return "out_of_stock"

        return "unknown"

    async def check_inventory(
        self,
        *,
        connection: ConnectedSystem,
        credentials: dict[str, str],
        input_payload: dict[str, Any],
        connector_configuration: dict[str, Any],
    ) -> ConnectorActionResult:
        """Check Shopify variant inventory through Storefront API."""

        shop_domain = self.get_shop_domain(
            credentials
        )

        storefront_access_token = (
            self.get_storefront_access_token(
                credentials
            )
        )

        item_id = input_payload.get("item_id")

        requested_quantity = input_payload.get(
            "requested_quantity"
        )

        location_id = input_payload.get(
            "location_id"
        )

        if not isinstance(item_id, str) or not item_id:
            raise ConnectorInputError(
                "A valid Shopify variant item_id is required."
            )

        if (
            not isinstance(requested_quantity, int)
            or isinstance(requested_quantity, bool)
            or requested_quantity < 1
        ):
            raise ConnectorInputError(
                "requested_quantity must be a positive integer."
            )

        if location_id is not None:
            raise ConnectorInputError(
                "Shopify Storefront inventory checks do not "
                "support location_id."
            )

        resolved_item_id, resolution = (
            await self.resolve_inventory_item_id(
                connection=connection,
                credentials=credentials,
                connector_configuration=(
                    connector_configuration
                ),
                item_reference=item_id,
            )
        )

        headers = {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "X-Shopify-Storefront-Access-Token": (
                storefront_access_token
            ),
        }

        response_payload = await self.perform_graphql_request(
            endpoint=self.get_storefront_endpoint(
                shop_domain
            ),
            headers=headers,
            request_payload={
                "query": self._inventory_check_query,
                "variables": {
                    "id": resolved_item_id,
                },
            },
            service_name="Shopify Storefront API",
        )

        graphql_errors = response_payload.get(
            "errors"
        )

        if graphql_errors:
            raise ConnectorRemoteError(
                self.extract_graphql_error_message(
                    graphql_errors,
                    default_message=(
                        "Shopify inventory check returned errors."
                    ),
                )
            )

        data = response_payload.get("data")

        if not isinstance(data, dict):
            raise ConnectorRemoteError(
                "Shopify inventory response did not include data."
            )

        variant = data.get("node")

        if variant is None:
            raise ConnectorInputError(
                "The requested Shopify variant was not found."
            )

        if not isinstance(variant, dict):
            raise ConnectorRemoteError(
                "Shopify returned an invalid inventory response."
            )

        if variant.get("__typename") != "ProductVariant":
            raise ConnectorInputError(
                "item_id must identify a Shopify ProductVariant."
            )

        available_for_sale = variant.get(
            "availableForSale"
        )

        currently_not_in_stock = variant.get(
            "currentlyNotInStock"
        )

        quantity_available = variant.get(
            "quantityAvailable"
        )

        if not isinstance(available_for_sale, bool):
            raise ConnectorRemoteError(
                "Shopify returned invalid availability data."
            )

        if not isinstance(
            currently_not_in_stock,
            bool,
        ):
            raise ConnectorRemoteError(
                "Shopify returned invalid backorder data."
            )

        if (
            quantity_available is not None
            and (
                not isinstance(quantity_available, int)
                or isinstance(quantity_available, bool)
            )
        ):
            raise ConnectorRemoteError(
                "Shopify returned invalid inventory quantity."
            )

        stock_status = self.resolve_inventory_status(
            available_for_sale=available_for_sale,
            currently_not_in_stock=(
                currently_not_in_stock
            ),
            quantity_available=quantity_available,
        )

        can_fulfill_requested_quantity: bool | None

        if quantity_available is not None:
            can_fulfill_requested_quantity = (
                available_for_sale
                and quantity_available
                >= requested_quantity
            )

        elif currently_not_in_stock:
            can_fulfill_requested_quantity = False

        else:
            can_fulfill_requested_quantity = None

        product = variant.get("product")

        normalized_product = None

        if isinstance(product, dict):
            normalized_product = {
                "external_id": product.get("id"),
                "title": product.get("title"),
                "handle": product.get("handle"),
            }

        return ConnectorActionResult(
            message=(
                "Inventory information retrieved successfully."
            ),
            output_payload={
                "item_id": variant.get("id"),
                "requested_item_reference": item_id,
                "resolved_from_reference": (
                    resolution is not None
                ),
                "resolution": resolution,
                "requested_quantity": requested_quantity,
                "quantity_available": quantity_available,
                "quantity_known": (
                    quantity_available is not None
                ),
                "available_for_sale": available_for_sale,
                "currently_not_in_stock": (
                    currently_not_in_stock
                ),
                "can_fulfill_requested_quantity": (
                    can_fulfill_requested_quantity
                ),
                "stock_status": stock_status,
                "location_id": None,
                "item": {
                    "external_id": variant.get("id"),
                    "title": variant.get("title"),
                    "sku": variant.get("sku"),
                    "product": normalized_product,
                },
            },
        )