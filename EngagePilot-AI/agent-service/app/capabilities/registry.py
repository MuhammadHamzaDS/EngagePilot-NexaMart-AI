from app.capabilities.base import BaseCapabilityHandler


class CapabilityHandlerRegistry:
    """Store capability handlers by implementation key."""

    def __init__(self) -> None:
        """Initialize an empty capability handler registry."""

        self._handlers: dict[
            str,
            BaseCapabilityHandler,
        ] = {}

    def register(
        self,
        handler: BaseCapabilityHandler,
    ) -> None:
        """Register or replace a capability handler."""

        normalized_key = (
            handler.implementation_key
            .strip()
            .lower()
        )

        if not normalized_key:
            raise ValueError(
                "Capability implementation key cannot be empty."
            )

        self._handlers[normalized_key] = handler

    def get(
        self,
        implementation_key: str,
    ) -> BaseCapabilityHandler | None:
        """Return a registered capability handler."""

        return self._handlers.get(
            implementation_key.strip().lower()
        )

    def keys(self) -> list[str]:
        """Return registered implementation keys."""

        return sorted(self._handlers.keys())


capability_handler_registry = CapabilityHandlerRegistry()