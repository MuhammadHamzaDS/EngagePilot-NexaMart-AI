from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from app.connectors.base import BaseConnectorAdapter
    from app.models.connected_system import ConnectedSystem


@dataclass(
    frozen=True,
    slots=True,
)
class CapabilityHandlerResult:
    """Normalized result returned by a capability handler."""

    message: str

    output_payload: dict[str, Any] = field(
        default_factory=dict,
    )


class BaseCapabilityHandler(ABC):
    """Base interface implemented by universal handlers."""

    implementation_key: str

    @abstractmethod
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
        """Execute a universal capability through a connector."""