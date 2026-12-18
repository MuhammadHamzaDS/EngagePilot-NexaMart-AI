from app.connectors.django_commerce import (
    DjangoCommerceConnectorAdapter,
)
from app.connectors.registry import (
    connector_adapter_registry,
)
from app.connectors.shopify_orders import (
    ShopifyOrdersConnectorAdapter,
)


connector_adapter_registry.register(
    ShopifyOrdersConnectorAdapter()
)

connector_adapter_registry.register(
    DjangoCommerceConnectorAdapter()
)


__all__ = [
    "connector_adapter_registry",
    "ShopifyOrdersConnectorAdapter",
    "DjangoCommerceConnectorAdapter",
]