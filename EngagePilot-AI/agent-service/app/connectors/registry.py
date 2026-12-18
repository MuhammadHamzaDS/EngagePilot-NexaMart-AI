from app.connectors.base import BaseConnectorAdapter


class ConnectorAdapterRegistry:
    """Store available connector adapter implementations."""

    def __init__(self) -> None:
        """Initialize an empty adapter registry."""

        self._adapters: dict[
            str,
            BaseConnectorAdapter,
        ] = {}

    def register(
        self,
        adapter: BaseConnectorAdapter,
    ) -> None:
        """Register or replace a connector adapter."""

        normalized_key = adapter.key.strip().lower()

        if not normalized_key:
            raise ValueError(
                "Connector adapter key cannot be empty."
            )

        self._adapters[normalized_key] = adapter

    def get(
        self,
        connector_key: str,
    ) -> BaseConnectorAdapter | None:
        """Return a registered adapter by connector key."""

        return self._adapters.get(
            connector_key.strip().lower()
        )

    def keys(self) -> list[str]:
        """Return registered connector adapter keys."""

        return sorted(self._adapters.keys())


connector_adapter_registry = ConnectorAdapterRegistry()