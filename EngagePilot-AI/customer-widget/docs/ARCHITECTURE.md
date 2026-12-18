# EngagePilot Customer Widget Architecture

## Product boundary

The Customer Widget belongs to EngagePilot, not to any merchant storefront codebase. Merchant sites load one public EngagePilot script. The widget is a standards-based Custom Element rendered inside Shadow DOM.

## Live gateway flow

```text
Merchant website / Shopify theme / WooCommerce storefront
                 |
                 | public script + connection_id
                 v
       EngagePilot Customer Widget SDK
                 |
                 | public config / short-lived session / chat
                 v
     EngagePilot Widget Gateway (/api/v1/widget)
                 |
                 v
          EngagePilot Agent Engine
                 |
        +--------+--------+
        |                 |
     Shopify          Django Commerce
        |                 |
        +---- future connectors ----+
```

## Identity levels

### Guest

A public browser can mint only a generated guest conversation identity. The agent exposes product search and inventory reads to this session; general and RAG routes also remain available. Customer-account capabilities are withheld.

### Verified customer

The existing trusted store-backend bootstrap can mint a signed customer session tied to a real store customer. That token can use the same widget gateway and enables the normal customer capability policies. Connector credentials never enter browser code.

## Origin controls

Two layers are used:

1. `WIDGET_CORS_ALLOWED_ORIGINS` enables browser CORS preflight at the Agent Service level.
2. `connected_system.settings.widget.allowed_origins` binds the actual widget request to the selected connected system.

Local localhost/127.0.0.1 origins are accepted by the widget endpoint for development when no per-connection origin allowlist exists.

## No connector coupling

The widget does not know whether the selected store is Shopify, Django Commerce, WooCommerce, or another future connector. It communicates only with the EngagePilot widget gateway and uses a public `connection_id`.
