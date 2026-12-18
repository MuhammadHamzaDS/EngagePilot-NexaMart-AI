from decimal import Decimal, InvalidOperation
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


class ProductsSearchHandler(BaseCapabilityHandler):
    """Universal products.search capability handler."""

    implementation_key = "commerce.products.search"

    @staticmethod
    def normalize_optional_text(
        value: Any,
        *,
        field_name: str,
        maximum_length: int = 160,
    ) -> str | None:
        """Normalize an optional text field."""

        if value is None:
            return None

        if not isinstance(value, str):
            raise CapabilityHandlerInputError(
                f"{field_name} must be a string."
            )

        normalized_value = " ".join(value.split())

        if not normalized_value:
            return None

        if len(normalized_value) > maximum_length:
            raise CapabilityHandlerInputError(
                f"{field_name} cannot exceed "
                f"{maximum_length} characters."
            )

        return normalized_value

    @staticmethod
    def normalize_price(
        value: Any,
        *,
        field_name: str,
    ) -> float | None:
        """Normalize an optional non-negative price."""

        if value is None:
            return None

        if isinstance(value, bool):
            raise CapabilityHandlerInputError(
                f"{field_name} must be a valid number."
            )

        try:
            normalized_value = Decimal(str(value))

        except (
            InvalidOperation,
            TypeError,
            ValueError,
        ) as exc:
            raise CapabilityHandlerInputError(
                f"{field_name} must be a valid number."
            ) from exc

        if normalized_value < 0:
            raise CapabilityHandlerInputError(
                f"{field_name} cannot be negative."
            )

        return float(normalized_value)

    @staticmethod
    def resolve_maximum_results(
        policy_settings: dict[str, Any],
        connector_configuration: dict[str, Any],
    ) -> int:
        """Resolve the maximum allowed result count."""

        configured_limit = connector_configuration.get(
            "maximum_results",
            policy_settings.get(
                "maximum_results",
                20,
            ),
        )

        if (
            not isinstance(configured_limit, int)
            or isinstance(configured_limit, bool)
            or configured_limit < 1
        ):
            return 20

        return min(
            configured_limit,
            100,
        )

    @classmethod
    def validate_input(
        cls,
        input_payload: dict[str, Any],
        policy_settings: dict[str, Any],
        connector_configuration: dict[str, Any],
    ) -> dict[str, Any]:
        """Validate universal product-search input."""

        query = input_payload.get("query")

        if not isinstance(query, str):
            raise CapabilityHandlerInputError(
                "Product search query is required."
            )

        normalized_query = " ".join(
            query.split()
        )

        if len(normalized_query) < 2:
            raise CapabilityHandlerInputError(
                "Product search query must contain "
                "at least 2 characters."
            )

        if len(normalized_query) > 200:
            raise CapabilityHandlerInputError(
                "Product search query cannot exceed "
                "200 characters."
            )

        maximum_results = cls.resolve_maximum_results(
            policy_settings,
            connector_configuration,
        )

        requested_limit = input_payload.get(
            "limit",
            10,
        )

        if (
            not isinstance(requested_limit, int)
            or isinstance(requested_limit, bool)
            or requested_limit < 1
        ):
            raise CapabilityHandlerInputError(
                "Search limit must be a positive integer."
            )

        limit = min(
            requested_limit,
            maximum_results,
        )

        cursor = cls.normalize_optional_text(
            input_payload.get("cursor"),
            field_name="cursor",
            maximum_length=1000,
        )

        available_only = input_payload.get(
            "available_only",
            True,
        )

        if not isinstance(available_only, bool):
            raise CapabilityHandlerInputError(
                "available_only must be true or false."
            )

        minimum_price = cls.normalize_price(
            input_payload.get("min_price"),
            field_name="min_price",
        )

        maximum_price = cls.normalize_price(
            input_payload.get("max_price"),
            field_name="max_price",
        )

        if (
            minimum_price is not None
            and maximum_price is not None
            and minimum_price > maximum_price
        ):
            raise CapabilityHandlerInputError(
                "min_price cannot be greater than max_price."
            )

        return {
            "query": normalized_query,
            "limit": limit,
            "cursor": cursor,
            "available_only": available_only,
            "min_price": minimum_price,
            "max_price": maximum_price,
            "vendor": cls.normalize_optional_text(
                input_payload.get("vendor"),
                field_name="vendor",
            ),
            "product_type": cls.normalize_optional_text(
                input_payload.get("product_type"),
                field_name="product_type",
            ),
            "tag": cls.normalize_optional_text(
                input_payload.get("tag"),
                field_name="tag",
            ),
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
        """Search products through the selected connector."""

        normalized_payload = self.validate_input(
            input_payload,
            policy_settings,
            connector_configuration,
        )

        try:
            connector_result = (
                await connector_adapter.search_products(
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