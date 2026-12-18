from __future__ import annotations

import re
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.connectors import (
    connector_adapter_registry,
)
from app.connectors.exceptions import (
    ConnectorAdapterError,
)
from app.repositories.connected_system import (
    connected_system_repository,
)
from app.repositories.connector_definition import (
    connector_definition_repository,
)
from app.services.connection_credential import (
    ConnectionCredentialNotFoundError,
    ConnectionCredentialUnavailableError,
    connection_credential_service,
)


class CapabilityArgumentResolutionError(Exception):
    """Raised when trusted capability arguments cannot be resolved."""


class CapabilityArgumentResolver:
    """
    Resolve natural-language arguments into trusted connector values.

    The language model may describe a product or order reference,
    but it must not choose customer IDs or invent platform IDs.
    """

    @staticmethod
    def normalize_text(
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
    def normalize_match_text(
        value: Any,
    ) -> str:
        """Normalize text for deterministic matching."""

        if not isinstance(
            value,
            str,
        ):
            return ""

        return " ".join(
            value.casefold().split()
        )

    @staticmethod
    def require_verified_customer(
        *,
        requested_by_type: str | None,
        requested_by_id: str | None,
    ) -> str:
        """
        Return trusted customer identity.

        Customer identity must come from backend requester context,
        never from model-generated capability arguments.
        """

        if requested_by_type != "customer":
            raise CapabilityArgumentResolutionError(
                "This capability requires an authenticated "
                "customer requester."
            )

        if (
            not isinstance(
                requested_by_id,
                str,
            )
            or not requested_by_id.strip()
        ):
            raise CapabilityArgumentResolutionError(
                "A verified customer identity is required."
            )

        return requested_by_id.strip()

    @staticmethod
    def require_customer_requester(
        *,
        requested_by_type: str | None,
    ) -> None:
        """Require a customer actor without requiring account login."""

        if requested_by_type != "customer":
            raise CapabilityArgumentResolutionError(
                "This cart capability requires a customer requester."
            )

    @classmethod
    def attach_verified_customer_identity(
        cls,
        *,
        input_payload: dict[str, Any],
        requested_by_type: str | None,
        requested_by_id: str | None,
    ) -> dict[str, Any]:
        """
        Attach trusted customer identity to a capability payload.

        Identity supplied by the model or external client is discarded.
        The only accepted customer identity comes from the authenticated
        backend requester context.
        """

        verified_customer_id = cls.require_verified_customer(
            requested_by_type=requested_by_type,
            requested_by_id=requested_by_id,
        )

        resolved_payload = dict(input_payload)

        for untrusted_key in (
            "customer_id",
            "verified_customer_id",
            "requester_type",
            "identity_source",
        ):
            resolved_payload.pop(
                untrusted_key,
                None,
            )

        resolved_payload["requester_type"] = "customer"
        resolved_payload["verified_customer_id"] = (
            verified_customer_id
        )
        resolved_payload["identity_source"] = (
            "verified_backend_requester"
        )

        return resolved_payload

    @staticmethod
    def normalize_cart_match_text(
        value: Any,
    ) -> str:
        """Normalize product/variant text used to match live cart lines."""

        if not isinstance(value, str):
            return ""

        normalized = re.sub(
            r"[^a-z0-9]+",
            " ",
            value.casefold(),
        )

        return " ".join(
            normalized.split()
        )

    @classmethod
    def cart_line_match_values(
        cls,
        line: dict[str, Any],
    ) -> set[str]:
        """Return human-readable values that may identify one cart line."""

        values: list[str] = []

        for key in (
            "product_title",
            "variant_title",
            "sku",
            "product_handle",
        ):
            value = line.get(key)

            if isinstance(value, str) and value.strip():
                values.append(value.strip())

        product_title = line.get(
            "product_title"
        )

        variant_title = line.get(
            "variant_title"
        )

        if (
            isinstance(product_title, str)
            and product_title.strip()
            and isinstance(variant_title, str)
            and variant_title.strip()
        ):
            values.append(
                f"{product_title.strip()} "
                f"{variant_title.strip()}"
            )

        return {
            cls.normalize_cart_match_text(
                value
            )
            for value in values
            if cls.normalize_cart_match_text(
                value
            )
        }

    @staticmethod
    def safe_cart_item(
        line: dict[str, Any],
    ) -> dict[str, Any]:
        """Return only safe cart-line details for audit/confirmation."""

        return {
            "product_title": line.get(
                "product_title"
            ),
            "variant_title": line.get(
                "variant_title"
            ),
            "sku": line.get("sku"),
            "quantity": line.get(
                "quantity"
            ),
            "unit_price": line.get(
                "unit_price"
            ),
            "line_total": line.get(
                "line_total"
            ),
            "currency": line.get(
                "currency"
            ),
        }

    @classmethod
    def select_cart_line(
        cls,
        *,
        lines: list[Any],
        item_reference: str | None,
        line_index: int | None,
    ) -> dict[str, Any]:
        """Select exactly one live cart line without guessing."""

        valid_lines = [
            line
            for line in lines
            if (
                isinstance(line, dict)
                and isinstance(
                    line.get("line_id"),
                    str,
                )
                and line.get(
                    "line_id"
                ).strip()
            )
        ]

        if not valid_lines:
            raise CapabilityArgumentResolutionError(
                "The cart is empty."
            )

        if line_index is not None:
            if (
                line_index < 1
                or line_index > len(
                    valid_lines
                )
            ):
                raise CapabilityArgumentResolutionError(
                    "The selected cart item number is outside "
                    "the current cart."
                )

            selected = valid_lines[
                line_index - 1
            ]

            if item_reference is None:
                return selected

            normalized_reference = (
                cls.normalize_cart_match_text(
                    item_reference
                )
            )

            if normalized_reference in (
                cls.cart_line_match_values(
                    selected
                )
            ):
                return selected

            raise CapabilityArgumentResolutionError(
                "The selected cart item number does not match "
                "the requested product."
            )

        if item_reference is None:
            raise CapabilityArgumentResolutionError(
                "Specify which cart item should be changed."
            )

        normalized_reference = (
            cls.normalize_cart_match_text(
                item_reference
            )
        )

        if not normalized_reference:
            raise CapabilityArgumentResolutionError(
                "A valid cart item reference is required."
            )

        exact_matches = [
            line
            for line in valid_lines
            if normalized_reference in (
                cls.cart_line_match_values(
                    line
                )
            )
        ]

        if len(exact_matches) == 1:
            return exact_matches[0]

        if len(exact_matches) > 1:
            raise CapabilityArgumentResolutionError(
                "More than one cart line exactly matches that "
                "product. Specify the variant or item number."
            )

        partial_matches: list[
            dict[str, Any]
        ] = []

        for line in valid_lines:
            values = (
                cls.cart_line_match_values(
                    line
                )
            )

            if any(
                normalized_reference in value
                or value in normalized_reference
                for value in values
            ):
                partial_matches.append(
                    line
                )

        if len(partial_matches) == 1:
            return partial_matches[0]

        if len(partial_matches) > 1:
            labels = []

            for line in partial_matches[:5]:
                product_title = line.get(
                    "product_title"
                )

                variant_title = line.get(
                    "variant_title"
                )

                label = (
                    str(product_title).strip()
                    if product_title is not None
                    else "Cart item"
                )

                if (
                    isinstance(
                        variant_title,
                        str,
                    )
                    and variant_title.strip()
                ):
                    label += (
                        f" ({variant_title.strip()})"
                    )

                labels.append(label)

            raise CapabilityArgumentResolutionError(
                "Multiple cart items matched the request: "
                + ", ".join(labels)
                + ". Specify the exact variant or item number."
            )

        raise CapabilityArgumentResolutionError(
            f"No cart item matched '{item_reference}'."
        )

    async def resolve_cart_get(
        self,
        session: AsyncSession,
        *,
        connection_id: UUID,
        input_payload: dict[str, Any],
        requested_by_type: str | None,
        requested_by_id: str | None,
    ) -> dict[str, Any]:
        """Resolve the verified customer's live cart for a read.

        A conversation cart reference is only a trusted hint. When it is
        absent, connectors may resolve a customer-scoped current cart from
        verified identity.
        """

        resolved_payload = self.attach_verified_customer_identity(
            input_payload=input_payload,
            requested_by_type=requested_by_type,
            requested_by_id=requested_by_id,
        )

        cart_id_hint = self.normalize_text(
            resolved_payload.get(
                "cart_id"
            )
        )

        verified_customer_id = resolved_payload[
            "verified_customer_id"
        ]

        cart = await self._load_live_cart(
            session,
            connection_id=connection_id,
            cart_id=cart_id_hint,
            verified_customer_id=verified_customer_id,
        )

        resolved_cart_id = self._resolved_cart_id(
            cart
        )

        return {
            "cart_id": resolved_cart_id,
            "requester_type": "customer",
            "verified_customer_id": verified_customer_id,
            "identity_source": "verified_backend_requester",
            "resolution_source": (
                "connected_store_current_cart"
                if (
                    cart_id_hint is None
                    or resolved_cart_id != cart_id_hint
                )
                else "connected_store_cart_reference"
            ),
        }

    async def resolve_cart_add_item(
        self,
        session: AsyncSession,
        *,
        connection_id: UUID,
        input_payload: dict[str, Any],
        requested_by_type: str | None,
        requested_by_id: str | None,
    ) -> dict[str, Any]:
        """Resolve one customer cart-add request before confirmation.

        Human product text is resolved through the connected store's
        catalog before the write is confirmed. This prevents the model
        from inventing platform identifiers and ensures the confirmed
        action is bound to one trusted product or variant.

        ``cart_id`` remains optional for a customer's first add-to-cart
        action because supported commerce connectors can create or resolve
        the active cart during execution.
        """

        resolved_payload = self.attach_verified_customer_identity(
            input_payload=input_payload,
            requested_by_type=requested_by_type,
            requested_by_id=requested_by_id,
        )

        cart_id = self.normalize_text(
            resolved_payload.get(
                "cart_id"
            )
        )

        item_reference = self.normalize_text(
            resolved_payload.get(
                "item_id"
            )
        )

        if item_reference is None:
            item_reference = self.normalize_text(
                resolved_payload.get(
                    "product_query"
                )
            )

        quantity = resolved_payload.get(
            "quantity"
        )

        if item_reference is None:
            raise CapabilityArgumentResolutionError(
                "A product name, SKU, or trusted item identifier is required."
            )

        if len(item_reference) > 500:
            raise CapabilityArgumentResolutionError(
                "The product reference is too long."
            )

        if (
            not isinstance(quantity, int)
            or isinstance(quantity, bool)
            or quantity < 1
        ):
            raise CapabilityArgumentResolutionError(
                "A positive whole-number quantity is required."
            )

        trusted_identifier_prefixes = (
            "gid://",
            "product:",
            "variant:",
        )

        normalized_identifier = item_reference.lower()

        if normalized_identifier.startswith(
            trusted_identifier_prefixes
        ):
            return {
                "cart_id": cart_id,
                "item_id": item_reference,
                "quantity": quantity,
                "item_reference": item_reference,
                "requester_type": "customer",
                "verified_customer_id": resolved_payload[
                    "verified_customer_id"
                ],
                "identity_source": "verified_backend_requester",
                "resolution_source": "trusted_item_identifier",
            }

        (
            connection,
            _connector_definition,
            connector_adapter,
            credentials,
        ) = await self.get_connector_context(
            session,
            connection_id=connection_id,
        )

        try:
            search_result = await connector_adapter.search_products(
                connection=connection,
                credentials=credentials,
                input_payload={
                    "query": item_reference,
                    "limit": 10,
                    "cursor": None,
                    "available_only": True,
                    "min_price": None,
                    "max_price": None,
                    "vendor": None,
                    "product_type": None,
                    "tag": None,
                },
                connector_configuration={},
            )
        except ConnectorAdapterError as exc:
            raise CapabilityArgumentResolutionError(
                f"Product resolution failed: {exc}"
            ) from exc

        products = search_result.output_payload.get(
            "products"
        )

        if not isinstance(products, list):
            raise CapabilityArgumentResolutionError(
                "The connected store returned an invalid product-search result."
            )

        product = self.select_product(
            products=products,
            product_query=item_reference,
        )

        raw_variants = product.get(
            "variants"
        )

        if not isinstance(raw_variants, list):
            raw_variants = []

        variants = [
            variant
            for variant in raw_variants
            if isinstance(variant, dict)
        ]

        variant_query = self.normalize_text(
            resolved_payload.get(
                "variant_query"
            )
        )

        selected_variant: dict[str, Any] | None = None

        if variants:
            if variant_query is not None:
                selected_variant = self.select_variant(
                    product=product,
                    variant_query=variant_query,
                )
            elif len(variants) == 1:
                selected_variant = variants[0]
            else:
                variant_names = [
                    str(
                        variant.get(
                            "title",
                            "Unnamed variant",
                        )
                    )
                    for variant in variants[:8]
                ]

                raise CapabilityArgumentResolutionError(
                    "This product has multiple variants. Specify the "
                    "required size, color, or variant. Available variants "
                    "include: "
                    + ", ".join(variant_names)
                )

        if selected_variant is not None:
            resolved_item_id = (
                selected_variant.get(
                    "external_id"
                )
                or selected_variant.get(
                    "id"
                )
            )
        else:
            resolved_item_id = (
                product.get(
                    "external_id"
                )
                or product.get(
                    "id"
                )
            )

        if (
            not isinstance(resolved_item_id, str)
            or not resolved_item_id.strip()
        ):
            raise CapabilityArgumentResolutionError(
                "The resolved catalog item does not have a trusted identifier."
            )

        trusted_payload: dict[str, Any] = {
            "cart_id": cart_id,
            "item_id": resolved_item_id.strip(),
            "item_reference": item_reference,
            "quantity": quantity,
            "requester_type": "customer",
            "verified_customer_id": resolved_payload[
                "verified_customer_id"
            ],
            "identity_source": "verified_backend_requester",
            "resolution_source": "connected_store_product_search",
        }

        product_title = product.get(
            "title"
        )

        if isinstance(product_title, str):
            trusted_payload[
                "resolved_product_title"
            ] = product_title

        if selected_variant is not None:
            variant_title = selected_variant.get(
                "title"
            )

            if isinstance(variant_title, str):
                trusted_payload[
                    "resolved_variant_title"
                ] = variant_title

        return trusted_payload

    @classmethod
    def _resolved_cart_id(
        cls,
        cart: dict[str, Any],
    ) -> str:
        """Return the trusted cart identifier produced by a connector."""

        cart_id = cls.normalize_text(
            cart.get(
                "cart_id",
                cart.get("id"),
            )
        )

        if cart_id is None:
            raise CapabilityArgumentResolutionError(
                "The connected store returned an invalid cart."
            )

        return cart_id

    async def _load_live_cart(
        self,
        session: AsyncSession,
        *,
        connection_id: UUID,
        cart_id: str | None,
        verified_customer_id: str,
    ) -> dict[str, Any]:
        """Load a live customer-owned cart through the selected connector.

        ``cart_id`` is an optional trusted hint. If absent, a connector may
        resolve the customer's current cart from verified customer identity.
        """

        (
            connection,
            _connector_definition,
            connector_adapter,
            credentials,
        ) = await self.get_connector_context(
            session,
            connection_id=connection_id,
        )

        async def load_from_connector(
            *,
            cart_reference: str | None,
        ) -> dict[str, Any]:
            connector_input: dict[str, Any] = {
                "verified_customer_id": verified_customer_id,
            }

            if cart_reference is not None:
                connector_input["cart_id"] = cart_reference

            cart_result = await connector_adapter.get_cart(
                connection=connection,
                credentials=credentials,
                input_payload=connector_input,
                connector_configuration={},
            )

            cart_payload = cart_result.output_payload.get(
                "cart"
            )

            if not isinstance(cart_payload, dict):
                cart_payload = dict(
                    cart_result.output_payload
                )

            return cart_payload

        try:
            cart = await load_from_connector(
                cart_reference=cart_id,
            )

        except ConnectorAdapterError as first_error:
            if cart_id is None:
                raise CapabilityArgumentResolutionError(
                    f"Cart resolution failed: {first_error}"
                ) from first_error

            # A conversation cart reference is only a cache/hint. It can
            # legitimately become stale when the customer edits the cart
            # elsewhere, checks out, or starts a new store cart. Retry once
            # using verified customer identity only so connectors that support
            # customer-scoped cart discovery can return the live current cart.
            try:
                cart = await load_from_connector(
                    cart_reference=None,
                )

            except ConnectorAdapterError as fallback_error:
                raise CapabilityArgumentResolutionError(
                    f"Cart resolution failed: {fallback_error}"
                ) from fallback_error

            return cart

        returned_cart_id = self._resolved_cart_id(
            cart
        )

        if (
            cart_id is not None
            and returned_cart_id != cart_id
        ):
            # Do not silently accept a different cart in response to an
            # explicit trusted hint. Re-resolve from verified customer
            # identity instead; connector ownership checks remain the source
            # of truth.
            try:
                return await load_from_connector(
                    cart_reference=None,
                )

            except ConnectorAdapterError as fallback_error:
                raise CapabilityArgumentResolutionError(
                    f"Cart resolution failed: {fallback_error}"
                ) from fallback_error

        return cart

    async def resolve_cart_line_action(
        self,
        session: AsyncSession,
        *,
        connection_id: UUID,
        input_payload: dict[str, Any],
        requested_by_type: str | None,
        requested_by_id: str | None,
        require_quantity: bool,
    ) -> dict[str, Any]:
        """Resolve a human cart-item reference to one trusted line ID."""

        resolved_payload = self.attach_verified_customer_identity(
            input_payload=input_payload,
            requested_by_type=requested_by_type,
            requested_by_id=requested_by_id,
        )

        # Platform IDs proposed by the model/client are never trusted.
        resolved_payload.pop(
            "line_id",
            None,
        )
        resolved_payload.pop(
            "line_ids",
            None,
        )
        resolved_payload.pop(
            "expected_line_ids",
            None,
        )

        cart_id = self.normalize_text(
            resolved_payload.get(
                "cart_id"
            )
        )


        item_reference = self.normalize_text(
            resolved_payload.get(
                "item_reference"
            )
        )

        line_index = resolved_payload.get(
            "line_index"
        )

        if (
            line_index is not None
            and (
                not isinstance(
                    line_index,
                    int,
                )
                or isinstance(
                    line_index,
                    bool,
                )
                or line_index < 1
            )
        ):
            raise CapabilityArgumentResolutionError(
                "line_index must be a positive whole number."
            )

        quantity = None

        if require_quantity:
            quantity = resolved_payload.get(
                "quantity"
            )

            if (
                not isinstance(quantity, int)
                or isinstance(quantity, bool)
                or quantity < 1
            ):
                raise CapabilityArgumentResolutionError(
                    "A positive whole-number quantity is required."
                )

        verified_customer_id = resolved_payload[
            "verified_customer_id"
        ]

        cart = await self._load_live_cart(
            session,
            connection_id=connection_id,
            cart_id=cart_id,
            verified_customer_id=verified_customer_id,
        )

        cart_id = self._resolved_cart_id(
            cart
        )

        raw_lines = cart.get(
            "lines",
            [],
        )

        if not isinstance(raw_lines, list):
            raise CapabilityArgumentResolutionError(
                "The connected store returned invalid cart lines."
            )

        selected_line = self.select_cart_line(
            lines=raw_lines,
            item_reference=item_reference,
            line_index=line_index,
        )

        if (
            require_quantity
            and selected_line.get(
                "can_update_quantity"
            )
            is False
        ):
            raise CapabilityArgumentResolutionError(
                "The selected cart item quantity cannot "
                "currently be changed."
            )

        if (
            not require_quantity
            and selected_line.get(
                "can_remove"
            )
            is False
        ):
            raise CapabilityArgumentResolutionError(
                "The selected cart item cannot currently be removed."
            )

        line_id = self.normalize_text(
            selected_line.get(
                "line_id"
            )
        )

        if line_id is None:
            raise CapabilityArgumentResolutionError(
                "The selected cart item does not have "
                "a trusted line identifier."
            )

        trusted_payload: dict[str, Any] = {
            "cart_id": cart_id,
            "line_id": line_id,
            "item_reference": item_reference,
            "line_index": line_index,
            "resolved_item": self.safe_cart_item(
                selected_line
            ),
            "resolution_source": (
                "connected_store_cart"
            ),
            "requester_type": "customer",
            "verified_customer_id": (
                verified_customer_id
            ),
            "identity_source": (
                "verified_backend_requester"
            ),
        }

        if require_quantity:
            trusted_payload[
                "quantity"
            ] = quantity

        return trusted_payload

    async def resolve_cart_clear(
        self,
        session: AsyncSession,
        *,
        connection_id: UUID,
        input_payload: dict[str, Any],
        requested_by_type: str | None,
        requested_by_id: str | None,
    ) -> dict[str, Any]:
        """Create a trusted customer-owned cart snapshot before clear."""

        resolved_payload = self.attach_verified_customer_identity(
            input_payload=input_payload,
            requested_by_type=requested_by_type,
            requested_by_id=requested_by_id,
        )

        cart_id = self.normalize_text(
            resolved_payload.get(
                "cart_id"
            )
        )


        verified_customer_id = resolved_payload[
            "verified_customer_id"
        ]

        cart = await self._load_live_cart(
            session,
            connection_id=connection_id,
            cart_id=cart_id,
            verified_customer_id=verified_customer_id,
        )

        cart_id = self._resolved_cart_id(
            cart
        )

        if cart.get(
            "has_more_lines"
        ) is True:
            raise CapabilityArgumentResolutionError(
                "This cart has too many lines to clear safely "
                "in one action."
            )

        raw_lines = cart.get(
            "lines",
            [],
        )

        if not isinstance(raw_lines, list):
            raise CapabilityArgumentResolutionError(
                "The connected store returned invalid cart lines."
            )

        valid_lines = [
            line
            for line in raw_lines
            if (
                isinstance(line, dict)
                and isinstance(
                    line.get("line_id"),
                    str,
                )
                and line.get(
                    "line_id"
                ).strip()
            )
        ]

        non_removable = [
            line
            for line in valid_lines
            if line.get(
                "can_remove"
            )
            is False
        ]

        if non_removable:
            raise CapabilityArgumentResolutionError(
                "One or more cart items cannot currently be removed."
            )

        return {
            "cart_id": cart_id,
            "expected_line_ids": [
                str(
                    line["line_id"]
                ).strip()
                for line in valid_lines
            ],
            "resolved_items": [
                self.safe_cart_item(
                    line
                )
                for line in valid_lines
            ],
            "resolved_total_quantity": (
                cart.get(
                    "total_quantity"
                )
            ),
            "resolution_source": (
                "connected_store_cart_snapshot"
            ),
            "requester_type": "customer",
            "verified_customer_id": (
                verified_customer_id
            ),
            "identity_source": (
                "verified_backend_requester"
            ),
        }

    async def resolve_checkout_prepare(
        self,
        session: AsyncSession,
        *,
        connection_id: UUID,
        input_payload: dict[str, Any],
        requested_by_type: str | None,
        requested_by_id: str | None,
    ) -> dict[str, Any]:
        """Create a trusted customer-owned cart snapshot before checkout."""

        resolved_payload = self.attach_verified_customer_identity(
            input_payload=input_payload,
            requested_by_type=requested_by_type,
            requested_by_id=requested_by_id,
        )

        cart_id = self.normalize_text(
            resolved_payload.get(
                "cart_id"
            )
        )


        verified_customer_id = resolved_payload[
            "verified_customer_id"
        ]

        cart = await self._load_live_cart(
            session,
            connection_id=connection_id,
            cart_id=cart_id,
            verified_customer_id=verified_customer_id,
        )

        cart_id = self._resolved_cart_id(
            cart
        )

        if cart.get("has_more_lines") is True:
            raise CapabilityArgumentResolutionError(
                "This cart has too many lines to prepare checkout safely."
            )

        raw_lines = cart.get("lines", [])

        if not isinstance(raw_lines, list):
            raise CapabilityArgumentResolutionError(
                "The connected store returned invalid cart lines."
            )

        valid_lines: list[dict[str, Any]] = []

        for raw_line in raw_lines:
            if not isinstance(raw_line, dict):
                continue

            line_id = self.normalize_text(
                raw_line.get("line_id")
            )
            quantity = raw_line.get(
                "quantity"
            )

            if (
                line_id is not None
                and isinstance(quantity, int)
                and not isinstance(quantity, bool)
                and quantity >= 1
            ):
                valid_lines.append(
                    raw_line
                )

        if not valid_lines:
            raise CapabilityArgumentResolutionError(
                "The cart is empty."
            )

        return {
            "cart_id": cart_id,
            "expected_lines": [
                {
                    "line_id": str(
                        line["line_id"]
                    ).strip(),
                    "quantity": line[
                        "quantity"
                    ],
                }
                for line in valid_lines
            ],
            "resolved_items": [
                self.safe_cart_item(
                    line
                )
                for line in valid_lines
            ],
            "resolved_total_quantity": cart.get(
                "total_quantity"
            ),
            "resolved_total_amount": cart.get(
                "total_amount"
            ),
            "resolved_currency": cart.get(
                "currency"
            ),
            "resolution_source": (
                "connected_store_checkout_snapshot"
            ),
            "requester_type": "customer",
            "verified_customer_id": (
                verified_customer_id
            ),
            "identity_source": (
                "verified_backend_requester"
            ),
        }

    async def resolve(
        self,
        session: AsyncSession,
        *,
        connection_id: UUID,
        capability_key: str,
        input_payload: dict[str, Any],
        requested_by_type: str | None = None,
        requested_by_id: str | None = None,
    ) -> dict[str, Any]:
        """
        Resolve trusted arguments for one capability.

        Optional requester arguments preserve compatibility with
        capabilities that do not require customer identity.
        """

        resolved_payload = dict(
            input_payload
        )

        # New customer abilities use the trusted actor injected from the
        # verified widget/agent session, never an ID proposed by the LLM.
        from app.capabilities.customer_actions import CUSTOMER_ACTION_BY_KEY
        if capability_key in CUSTOMER_ACTION_BY_KEY:
            return self.attach_verified_customer_identity(
                input_payload=resolved_payload,
                requested_by_type=requested_by_type,
                requested_by_id=requested_by_id,
            )

        if capability_key == "cart.get":
            return await self.resolve_cart_get(
                session,
                connection_id=connection_id,
                input_payload=resolved_payload,
                requested_by_type=requested_by_type,
                requested_by_id=requested_by_id,
            )

        if capability_key == "cart.add_item":
            return await self.resolve_cart_add_item(
                session,
                connection_id=connection_id,
                input_payload=resolved_payload,
                requested_by_type=requested_by_type,
                requested_by_id=requested_by_id,
            )

        if capability_key == "cart.remove_item":
            return await self.resolve_cart_line_action(
                session,
                connection_id=connection_id,
                input_payload=resolved_payload,
                requested_by_type=requested_by_type,
                requested_by_id=requested_by_id,
                require_quantity=False,
            )

        if capability_key == "cart.update_quantity":
            return await self.resolve_cart_line_action(
                session,
                connection_id=connection_id,
                input_payload=resolved_payload,
                requested_by_type=requested_by_type,
                requested_by_id=requested_by_id,
                require_quantity=True,
            )

        if capability_key == "cart.clear":
            return await self.resolve_cart_clear(
                session,
                connection_id=connection_id,
                input_payload=resolved_payload,
                requested_by_type=requested_by_type,
                requested_by_id=requested_by_id,
            )

        if capability_key == "checkout.prepare":
            return await self.resolve_checkout_prepare(
                session,
                connection_id=connection_id,
                input_payload=resolved_payload,
                requested_by_type=requested_by_type,
                requested_by_id=requested_by_id,
            )

        if capability_key == "inventory.check":
            return await self.resolve_inventory_check(
                session,
                connection_id=connection_id,
                input_payload=resolved_payload,
            )

        if capability_key == "inventory.update":
            return await self.resolve_inventory_update(
                session,
                connection_id=connection_id,
                input_payload=resolved_payload,
            )

        if capability_key == "orders.list":
            return await self.resolve_orders_list(
                session,
                connection_id=connection_id,
                input_payload=resolved_payload,
                requested_by_type=requested_by_type,
                requested_by_id=requested_by_id,
            )

        if capability_key == "orders.cancel":
            return await self.resolve_orders_cancel(
                session,
                connection_id=connection_id,
                input_payload=resolved_payload,
                requested_by_type=requested_by_type,
                requested_by_id=requested_by_id,
            )

        return resolved_payload

    async def get_connector_context(
        self,
        session: AsyncSession,
        *,
        connection_id: UUID,
    ) -> tuple[
        Any,
        Any,
        Any,
        dict[str, str],
    ]:
        """
        Load connection, connector definition, adapter and credentials.
        """

        connection = (
            await connected_system_repository.get_by_id(
                session,
                connection_id,
            )
        )

        if connection is None:
            raise CapabilityArgumentResolutionError(
                "Connected system was not found."
            )

        connector_definition = (
            await connector_definition_repository.get_by_id(
                session,
                connection.connector_definition_id,
            )
        )

        if connector_definition is None:
            raise CapabilityArgumentResolutionError(
                "Connector definition was not found."
            )

        connector_adapter = (
            connector_adapter_registry.get(
                connector_definition.key
            )
        )

        if connector_adapter is None:
            raise CapabilityArgumentResolutionError(
                "No connector adapter is registered for "
                f"'{connector_definition.key}'."
            )

        try:
            credentials = (
                await connection_credential_service
                .get_decrypted_credentials(
                    session,
                    connection_id=connection.id,
                )
            )

        except ConnectionCredentialNotFoundError as exc:
            raise CapabilityArgumentResolutionError(
                "Connection credentials were not found."
            ) from exc

        except ConnectionCredentialUnavailableError as exc:
            raise CapabilityArgumentResolutionError(
                str(exc)
            ) from exc

        return (
            connection,
            connector_definition,
            connector_adapter,
            credentials,
        )

    async def resolve_orders_list(
        self,
        session: AsyncSession,
        *,
        connection_id: UUID,
        input_payload: dict[str, Any],
        requested_by_type: str | None,
        requested_by_id: str | None,
    ) -> dict[str, Any]:
        """
        Attach verified backend customer identity to orders.list.

        The model is not allowed to choose the customer ID.
        """

        del session
        del connection_id

        verified_customer_id = (
            self.require_verified_customer(
                requested_by_type=requested_by_type,
                requested_by_id=requested_by_id,
            )
        )

        resolved_payload = dict(
            input_payload
        )

        # Never trust model/customer supplied identity fields.
        resolved_payload.pop(
            "customer_id",
            None,
        )

        resolved_payload.pop(
            "verified_customer_id",
            None,
        )

        resolved_payload.pop(
            "requester_type",
            None,
        )

        limit = resolved_payload.get(
            "limit"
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

        resolved_payload[
            "requester_type"
        ] = "customer"

        resolved_payload[
            "verified_customer_id"
        ] = verified_customer_id

        resolved_payload[
            "limit"
        ] = limit

        resolved_payload[
            "identity_source"
        ] = "verified_backend_requester"

        return resolved_payload

    async def resolve_orders_cancel(
        self,
        session: AsyncSession,
        *,
        connection_id: UUID,
        input_payload: dict[str, Any],
        requested_by_type: str | None,
        requested_by_id: str | None,
    ) -> dict[str, Any]:
        """
        Resolve an order reference to one exact customer-owned order.

        Ownership is checked through the connector before the
        confirmation execution record is created.
        """

        verified_customer_id = (
            self.require_verified_customer(
                requested_by_type=requested_by_type,
                requested_by_id=requested_by_id,
            )
        )

        resolved_payload = dict(
            input_payload
        )

        # Remove any identity supplied by the model/client.
        resolved_payload.pop(
            "customer_id",
            None,
        )

        resolved_payload.pop(
            "verified_customer_id",
            None,
        )

        resolved_payload.pop(
            "requester_type",
            None,
        )

        # Do not trust a model-generated order_id.
        resolved_payload.pop(
            "order_id",
            None,
        )

        order_reference = (
            self.normalize_text(
                resolved_payload.get(
                    "order_reference"
                )
            )
        )

        if order_reference is None:
            raise CapabilityArgumentResolutionError(
                "An order number or order reference is required "
                "before the order can be cancelled."
            )

        if len(order_reference) > 80:
            raise CapabilityArgumentResolutionError(
                "The order reference is too long."
            )

        (
            connection,
            _connector_definition,
            connector_adapter,
            credentials,
        ) = await self.get_connector_context(
            session,
            connection_id=connection_id,
        )

        try:
            resolution_result = (
                await connector_adapter
                .resolve_customer_order(
                    connection=connection,
                    credentials=credentials,
                    input_payload={
                        "order_reference": (
                            order_reference
                        ),
                        "verified_customer_id": (
                            verified_customer_id
                        ),
                    },
                    connector_configuration={},
                )
            )

        except ConnectorAdapterError as exc:
            raise CapabilityArgumentResolutionError(
                f"Order resolution failed: {exc}"
            ) from exc

        output_payload = (
            resolution_result.output_payload
        )

        ownership_verified = (
            output_payload.get(
                "ownership_verified"
            )
            is True
        )

        if not ownership_verified:
            raise CapabilityArgumentResolutionError(
                "Order ownership could not be verified."
            )

        order_id = (
            self.normalize_text(
                output_payload.get(
                    "order_id"
                )
            )
        )

        if order_id is None:
            raise CapabilityArgumentResolutionError(
                "The resolved order does not have "
                "a trusted external identifier."
            )

        resolved_payload[
            "requester_type"
        ] = "customer"

        resolved_payload[
            "verified_customer_id"
        ] = verified_customer_id

        resolved_payload[
            "order_reference"
        ] = order_reference

        resolved_payload[
            "order_id"
        ] = order_id

        resolved_payload[
            "ownership_verified"
        ] = True

        resolved_payload[
            "identity_source"
        ] = "verified_backend_requester"

        resolved_payload[
            "resolution_source"
        ] = "connected_store_customer_order"

        order_name = output_payload.get(
            "order_name"
        )

        if isinstance(
            order_name,
            str,
        ):
            resolved_payload[
                "resolved_order_name"
            ] = order_name

        financial_status = (
            output_payload.get(
                "financial_status"
            )
        )

        if isinstance(
            financial_status,
            str,
        ):
            resolved_payload[
                "resolved_financial_status"
            ] = financial_status

        fulfillment_status = (
            output_payload.get(
                "fulfillment_status"
            )
        )

        if isinstance(
            fulfillment_status,
            str,
        ):
            resolved_payload[
                "resolved_fulfillment_status"
            ] = fulfillment_status

        total_amount = (
            output_payload.get(
                "total_amount"
            )
        )

        if total_amount is not None:
            resolved_payload[
                "resolved_total_amount"
            ] = total_amount

        currency = output_payload.get(
            "currency"
        )

        if isinstance(
            currency,
            str,
        ):
            resolved_payload[
                "resolved_currency"
            ] = currency

        created_at = output_payload.get(
            "created_at"
        )

        if created_at is not None:
            resolved_payload[
                "resolved_created_at"
            ] = created_at

        items = output_payload.get(
            "items"
        )

        if isinstance(
            items,
            list,
        ):
            resolved_payload[
                "resolved_items"
            ] = items

        return resolved_payload


    async def resolve_inventory_check(
        self,
        session: AsyncSession,
        *,
        connection_id: UUID,
        input_payload: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Resolve inventory.check human product text through trusted store data.

        The language model/router is never trusted to invent platform IDs.
        Simple products may resolve to a product identifier. Products with
        variants resolve to one exact variant; ambiguous variant selections
        are rejected instead of guessed.
        """

        resolved_payload = dict(
            input_payload
        )

        requested_quantity = resolved_payload.get(
            "requested_quantity",
            1,
        )

        if (
            not isinstance(
                requested_quantity,
                int,
            )
            or isinstance(
                requested_quantity,
                bool,
            )
            or requested_quantity < 1
        ):
            raise CapabilityArgumentResolutionError(
                "inventory.check requires requested_quantity to be "
                "a positive whole number."
            )

        resolved_payload[
            "requested_quantity"
        ] = requested_quantity

        item_id = self.normalize_text(
            resolved_payload.get(
                "item_id"
            )
        )

        trusted_identifier_prefixes = (
            "gid://",
            "product:",
            "variant:",
        )

        if (
            item_id is not None
            and item_id.lower().startswith(
                trusted_identifier_prefixes
            )
        ):
            resolved_payload[
                "item_id"
            ] = item_id
            resolved_payload[
                "resolution_source"
            ] = "trusted_item_identifier"

            return resolved_payload

        product_query = self.normalize_text(
            resolved_payload.get(
                "product_query"
            )
        )

        if product_query is None:
            product_query = item_id

        if product_query is None:
            raise CapabilityArgumentResolutionError(
                "A product name, SKU, or trusted item identifier is "
                "required before inventory can be checked."
            )

        if len(product_query) > 500:
            raise CapabilityArgumentResolutionError(
                "The product search text is too long."
            )

        variant_query = self.normalize_text(
            resolved_payload.get(
                "variant_query"
            )
        )

        if (
            variant_query is not None
            and len(variant_query) > 200
        ):
            raise CapabilityArgumentResolutionError(
                "The variant search text is too long."
            )

        (
            connection,
            _connector_definition,
            connector_adapter,
            credentials,
        ) = await self.get_connector_context(
            session,
            connection_id=connection_id,
        )

        try:
            search_result = await connector_adapter.search_products(
                connection=connection,
                credentials=credentials,
                input_payload={
                    "query": product_query,
                    "limit": 10,
                    "cursor": None,
                    "available_only": False,
                    "min_price": None,
                    "max_price": None,
                    "vendor": None,
                    "product_type": None,
                    "tag": None,
                },
                connector_configuration={},
            )
        except ConnectorAdapterError as exc:
            raise CapabilityArgumentResolutionError(
                f"Product resolution failed: {exc}"
            ) from exc

        products = search_result.output_payload.get(
            "products"
        )

        if not isinstance(
            products,
            list,
        ):
            raise CapabilityArgumentResolutionError(
                "The connected store returned an invalid product search "
                "response."
            )

        products = [
            product
            for product in products
            if isinstance(
                product,
                dict,
            )
        ]

        if not products:
            raise CapabilityArgumentResolutionError(
                f"No product matched '{product_query}'."
            )

        def normalize_match_text(
            value: Any,
        ) -> str:
            if value is None:
                return ""

            text = str(
                value
            ).casefold()

            return " ".join(
                "".join(
                    character
                    if character.isalnum()
                    else " "
                    for character in text
                ).split()
            )

        normalized_product_query = normalize_match_text(
            product_query
        )

        def product_identifier(
            product: dict[str, Any],
        ) -> str | None:
            for key in (
                "external_id",
                "id",
                "product_id",
            ):
                value = self.normalize_text(
                    product.get(
                        key
                    )
                )

                if value is not None:
                    return value

            return None

        def variant_identifier(
            variant: dict[str, Any],
        ) -> str | None:
            for key in (
                "external_id",
                "id",
                "variant_id",
            ):
                value = self.normalize_text(
                    variant.get(
                        key
                    )
                )

                if value is not None:
                    return value

            return None

        selected_product: dict[str, Any] | None = None

        if len(products) == 1:
            selected_product = products[
                0
            ]
        else:
            exact_matches: list[
                dict[str, Any]
            ] = []

            for product in products:
                exact_values = (
                    product.get(
                        "title"
                    ),
                    product.get(
                        "name"
                    ),
                    product.get(
                        "sku"
                    ),
                    product_identifier(
                        product
                    ),
                )

                if any(
                    normalize_match_text(
                        value
                    )
                    == normalized_product_query
                    for value in exact_values
                    if value is not None
                ):
                    exact_matches.append(
                        product
                    )

            if len(exact_matches) == 1:
                selected_product = exact_matches[
                    0
                ]
            else:
                query_tokens = {
                    token
                    for token in normalized_product_query.split()
                    if token
                }

                token_matches: list[
                    dict[str, Any]
                ] = []

                if query_tokens:
                    for product in products:
                        searchable_text = normalize_match_text(
                            " ".join(
                                str(
                                    value
                                )
                                for value in (
                                    product.get(
                                        "title"
                                    ),
                                    product.get(
                                        "name"
                                    ),
                                    product.get(
                                        "sku"
                                    ),
                                )
                                if value is not None
                            )
                        )

                        searchable_tokens = set(
                            searchable_text.split()
                        )

                        if query_tokens.issubset(
                            searchable_tokens
                        ):
                            token_matches.append(
                                product
                            )

                if len(token_matches) == 1:
                    selected_product = token_matches[
                        0
                    ]

        if selected_product is None:
            raise CapabilityArgumentResolutionError(
                "Multiple products matched the inventory request. "
                "Please specify the product more precisely."
            )

        raw_variants = selected_product.get(
            "variants"
        )

        variants = (
            [
                variant
                for variant in raw_variants
                if isinstance(
                    variant,
                    dict,
                )
            ]
            if isinstance(
                raw_variants,
                list,
            )
            else []
        )

        selected_variant: dict[str, Any] | None = None

        if variant_query is not None:
            selected_variant = self.select_variant(
                product=selected_product,
                variant_query=variant_query,
            )

        elif len(variants) == 1:
            selected_variant = variants[
                0
            ]

        elif len(variants) > 1:
            selected_variant = self.select_variant(
                product=selected_product,
                variant_query=None,
            )

        if selected_variant is not None:
            resolved_item_id = variant_identifier(
                selected_variant
            )

            if resolved_item_id is None:
                raise CapabilityArgumentResolutionError(
                    "The connected store variant does not expose a trusted "
                    "identifier."
                )

            resolved_payload[
                "item_id"
            ] = resolved_item_id
            resolved_payload[
                "resolved_variant_title"
            ] = (
                selected_variant.get(
                    "title"
                )
                or selected_variant.get(
                    "name"
                )
            )
        else:
            resolved_item_id = product_identifier(
                selected_product
            )

            if resolved_item_id is None:
                raise CapabilityArgumentResolutionError(
                    "The connected store product does not expose a trusted "
                    "identifier."
                )

            resolved_payload[
                "item_id"
            ] = resolved_item_id

        resolved_payload[
            "product_query"
        ] = product_query
        resolved_payload[
            "resolution_source"
        ] = "connected_store_product_search"
        resolved_payload[
            "resolved_product_title"
        ] = (
            selected_product.get(
                "title"
            )
            or selected_product.get(
                "name"
            )
        )

        return resolved_payload


    async def resolve_inventory_update(
        self,
        session: AsyncSession,
        *,
        connection_id: UUID,
        input_payload: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Resolve inventory.update product text into an exact variant ID.
        """

        resolved_payload = dict(
            input_payload
        )

        quantity = resolved_payload.get(
            "quantity"
        )

        if (
            not isinstance(
                quantity,
                int,
            )
            or isinstance(
                quantity,
                bool,
            )
            or quantity < 0
        ):
            raise CapabilityArgumentResolutionError(
                "inventory.update requires a whole-number "
                "quantity greater than or equal to zero."
            )

        item_id = self.normalize_text(
            resolved_payload.get(
                "item_id"
            )
        )

        if item_id is not None:
            resolved_payload[
                "item_id"
            ] = item_id

            return resolved_payload

        product_query = self.normalize_text(
            resolved_payload.get(
                "product_query"
            )
        )

        if product_query is None:
            raise CapabilityArgumentResolutionError(
                "A product name or verified item_id is required "
                "before inventory can be updated."
            )

        if len(product_query) > 200:
            raise CapabilityArgumentResolutionError(
                "The product search text is too long."
            )

        variant_query = self.normalize_text(
            resolved_payload.get(
                "variant_query"
            )
        )

        if (
            variant_query is not None
            and len(variant_query) > 200
        ):
            raise CapabilityArgumentResolutionError(
                "The variant search text is too long."
            )

        (
            connection,
            _connector_definition,
            connector_adapter,
            credentials,
        ) = await self.get_connector_context(
            session,
            connection_id=connection_id,
        )

        try:
            search_result = (
                await connector_adapter.search_products(
                    connection=connection,
                    credentials=credentials,
                    input_payload={
                        "query": product_query,
                        "limit": 10,
                        "cursor": None,
                        "available_only": False,
                        "min_price": None,
                        "max_price": None,
                        "vendor": None,
                        "product_type": None,
                        "tag": None,
                    },
                    connector_configuration={},
                )
            )

        except ConnectorAdapterError as exc:
            raise CapabilityArgumentResolutionError(
                f"Product resolution failed: {exc}"
            ) from exc

        products = (
            search_result.output_payload.get(
                "products"
            )
        )

        if not isinstance(
            products,
            list,
        ):
            raise CapabilityArgumentResolutionError(
                "The connected store returned an invalid "
                "product-search result."
            )

        product = self.select_product(
            products=products,
            product_query=product_query,
        )

        raw_variants = product.get(
            "variants"
        )

        variants = (
            [
                variant
                for variant in raw_variants
                if isinstance(
                    variant,
                    dict,
                )
            ]
            if isinstance(
                raw_variants,
                list,
            )
            else []
        )

        selected_variant: dict[str, Any] | None = None

        if variants:
            selected_variant = self.select_variant(
                product=product,
                variant_query=variant_query,
            )

            resolved_item_id = (
                selected_variant.get(
                    "external_id"
                )
                or selected_variant.get(
                    "id"
                )
            )

            if (
                not isinstance(
                    resolved_item_id,
                    str,
                )
                or not resolved_item_id.strip()
            ):
                raise CapabilityArgumentResolutionError(
                    "The resolved product variant does not have "
                    "a trusted external identifier."
                )

            resolved_item_id = (
                resolved_item_id.strip()
            )

        else:
            if variant_query is not None:
                raise CapabilityArgumentResolutionError(
                    "The resolved product does not expose variants, "
                    "so a variant-specific inventory update cannot "
                    "be applied."
                )

            resolved_item_id = (
                product.get(
                    "external_id"
                )
                or product.get(
                    "id"
                )
            )

            if (
                not isinstance(
                    resolved_item_id,
                    str,
                )
                or not resolved_item_id.strip()
            ):
                raise CapabilityArgumentResolutionError(
                    "The resolved product does not have "
                    "a trusted external identifier."
                )

            resolved_item_id = (
                resolved_item_id.strip()
            )

        resolved_payload[
            "item_id"
        ] = resolved_item_id

        resolved_payload[
            "product_query"
        ] = product_query

        resolved_payload[
            "variant_query"
        ] = variant_query

        product_title = product.get(
            "title"
        )

        if isinstance(
            product_title,
            str,
        ):
            resolved_payload[
                "resolved_product_title"
            ] = product_title

        if selected_variant is not None:
            variant_title = (
                selected_variant.get(
                    "title"
                )
            )

            if isinstance(
                variant_title,
                str,
            ):
                resolved_payload[
                    "resolved_variant_title"
                ] = variant_title

        resolved_payload[
            "resolution_source"
        ] = "connected_store_product_search"

        return resolved_payload

    def select_product(
        self,
        *,
        products: list[Any],
        product_query: str,
    ) -> dict[str, Any]:
        """Select one product without guessing."""

        valid_products = [
            product
            for product in products
            if isinstance(
                product,
                dict,
            )
        ]

        if not valid_products:
            raise CapabilityArgumentResolutionError(
                f"No product matched '{product_query}'."
            )

        normalized_query = (
            self.normalize_match_text(
                product_query
            )
        )

        exact_matches = [
            product
            for product in valid_products
            if self.normalize_match_text(
                product.get(
                    "title"
                )
            )
            == normalized_query
        ]

        if len(exact_matches) == 1:
            return exact_matches[0]

        if len(exact_matches) > 1:
            raise CapabilityArgumentResolutionError(
                "Multiple products have the same matching title. "
                "A more specific product description is required."
            )

        partial_matches = [
            product
            for product in valid_products
            if (
                normalized_query
                in self.normalize_match_text(
                    product.get(
                        "title"
                    )
                )
                or self.normalize_match_text(
                    product.get(
                        "title"
                    )
                )
                in normalized_query
            )
        ]

        if len(partial_matches) == 1:
            return partial_matches[0]

        if len(partial_matches) > 1:
            matching_titles = [
                str(
                    product.get(
                        "title",
                        "Unknown product",
                    )
                )
                for product in partial_matches[:5]
            ]

            raise CapabilityArgumentResolutionError(
                "Multiple products matched the request: "
                + ", ".join(
                    matching_titles
                )
                + ". A more specific product name is required."
            )

        if len(valid_products) == 1:
            return valid_products[0]

        raise CapabilityArgumentResolutionError(
            f"No unique product matched '{product_query}'."
        )

    def select_variant(
        self,
        *,
        product: dict[str, Any],
        variant_query: str | None,
    ) -> dict[str, Any]:
        """Select one exact product variant without guessing."""

        raw_variants = product.get(
            "variants"
        )

        if not isinstance(
            raw_variants,
            list,
        ):
            raise CapabilityArgumentResolutionError(
                "The resolved product did not return variants."
            )

        variants = [
            variant
            for variant in raw_variants
            if isinstance(
                variant,
                dict,
            )
        ]

        if not variants:
            raise CapabilityArgumentResolutionError(
                "The resolved product does not have "
                "a usable variant."
            )

        if variant_query is None:
            if len(variants) == 1:
                return variants[0]

            variant_names = [
                str(
                    variant.get(
                        "title",
                        "Unnamed variant",
                    )
                )
                for variant in variants[:8]
            ]

            raise CapabilityArgumentResolutionError(
                "This product has multiple variants. "
                "Specify the required size, color, or variant. "
                "Available variants include: "
                + ", ".join(
                    variant_names
                )
            )

        normalized_variant_query = (
            self.normalize_match_text(
                variant_query
            )
        )

        exact_title_matches = [
            variant
            for variant in variants
            if self.normalize_match_text(
                variant.get(
                    "title"
                )
            )
            == normalized_variant_query
        ]

        if len(exact_title_matches) == 1:
            return exact_title_matches[0]

        query_tokens = set(
            normalized_variant_query.split()
        )

        descriptive_matches: list[
            dict[str, Any]
        ] = []

        for variant in variants:
            variant_text = (
                self.build_variant_match_text(
                    variant
                )
            )

            variant_tokens = set(
                variant_text.split()
            )

            if (
                query_tokens
                and query_tokens.issubset(
                    variant_tokens
                )
            ):
                descriptive_matches.append(
                    variant
                )

        if len(descriptive_matches) == 1:
            return descriptive_matches[0]

        if len(descriptive_matches) > 1:
            raise CapabilityArgumentResolutionError(
                "More than one product variant matched "
                f"'{variant_query}'. Please be more specific."
            )

        raise CapabilityArgumentResolutionError(
            "No product variant matched "
            f"'{variant_query}'."
        )

    def build_variant_match_text(
        self,
        variant: dict[str, Any],
    ) -> str:
        """Build searchable normalized text for one variant."""

        text_parts: list[str] = []

        title = variant.get(
            "title"
        )

        if isinstance(
            title,
            str,
        ):
            text_parts.append(
                title
            )

        sku = variant.get(
            "sku"
        )

        if isinstance(
            sku,
            str,
        ):
            text_parts.append(
                sku
            )

        options = variant.get(
            "options"
        )

        if isinstance(
            options,
            list,
        ):
            for option in options:
                if not isinstance(
                    option,
                    dict,
                ):
                    continue

                option_name = option.get(
                    "name"
                )

                option_value = option.get(
                    "value"
                )

                if isinstance(
                    option_name,
                    str,
                ):
                    text_parts.append(
                        option_name
                    )

                if isinstance(
                    option_value,
                    str,
                ):
                    text_parts.append(
                        option_value
                    )

        return self.normalize_match_text(
            " ".join(
                text_parts
            )
        )


capability_argument_resolver = (
    CapabilityArgumentResolver()
)