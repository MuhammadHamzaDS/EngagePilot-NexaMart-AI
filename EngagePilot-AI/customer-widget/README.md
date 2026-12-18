# EngagePilot Customer Widget v0.3.1

Standalone customer-facing EngagePilot widget for Shopify, Django ecommerce, WooCommerce, and other websites.

## Product boundary

This widget belongs to EngagePilot. It is **not** a React component copied into a merchant storefront. A merchant website only loads the public script and supplies a public EngagePilot `connection_id` plus the public widget gateway URL.

- No React dependency on the merchant site.
- No CSS file required.
- Shadow DOM isolation prevents style collisions.
- Floating launcher + premium responsive chat panel.
- Product search, inventory, RAG and confirmation UI.
- No connector API token or organization secret is exposed to the browser.

## Live local test

Run the Agent Service on port `8001`, then embed:

```html
<script
  src="/path/to/engagepilot-widget.js"
  data-engagepilot
  data-connection-id="YOUR_CONNECTED_SYSTEM_UUID"
  data-bridge-url="http://127.0.0.1:8001/api/v1/widget"
  data-identity-bridge-url="http://127.0.0.1:8000/api/integrations/engagepilot/widget/customer-session/"
  data-auth-token-storage-key="access_token"
  data-exclude-paths="/login,/register,/forgot-password,/reset-password,/verify-email,/admin"
  data-position="bottom-right"
  data-demo="false"
></script>
```

The SDK calls:

- `GET {bridge-url}/config/{connection_id}`
- `POST {bridge-url}/session`
- `POST {bridge-url}/chat`
- `POST {bridge-url}/actions/confirm`
- `POST {bridge-url}/actions/cancel`

## v0.3.1 CORS fix

The widget uses bearer/session tokens in request headers, not cross-site cookies. All SDK fetch requests therefore use `credentials: "omit"`. This avoids requiring `Access-Control-Allow-Credentials: true` on merchant and Agent Service CORS responses while preserving authenticated customer identity through the `Authorization` header and `X-EngagePilot-Customer-Token`.

For Django local development, the storefront origin still needs to be allowed, for example:

```python
CORS_ALLOWED_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]
```

`CORS_ALLOW_CREDENTIALS = True` is not required for this widget bearer-token flow.

## Guest safety model

A browser-created widget session is a **guest** session, not a verified customer account. Guest sessions can use safe read-only store capabilities such as:

- product search;
- inventory checks;
- general agent responses;
- RAG / store knowledge answers.

Cart, checkout and order/customer-account capabilities are intentionally withheld from guest sessions. The existing trusted store-backend customer bootstrap upgrades the flow to a verified customer session without exposing connector credentials in the browser.

## Public configuration

The Agent Service can read optional settings from the connected system's `settings.widget` object:

```json
{
  "widget": {
    "enabled": true,
    "brand_name": "EngagePilot",
    "welcome_message": "Hi! How can I help?",
    "accent": "#C6FF3D",
    "position": "bottom-right",
    "allowed_origins": [
      "https://shop.example.com"
    ],
    "quick_actions": [
      {"label": "Find products", "prompt": "What products are available?"},
      {"label": "Check stock", "prompt": "Check stock for JBL headphones"}
    ]
  }
}
```

For local development, localhost and `127.0.0.1` browser origins are accepted by the endpoint when a per-connection allowlist has not yet been configured. Production storefronts should configure exact allowed origins.

## CORS

Add storefront origins to the Agent Service environment variable:

```env
WIDGET_CORS_ALLOWED_ORIGINS=["https://shop.example.com"]
```

The global CORS preflight allows only configured origins, while the widget endpoint additionally checks the selected connection's `settings.widget.allowed_origins`.

## Public JavaScript API

```js
window.EngagePilotWidget.open();
window.EngagePilotWidget.close();
window.EngagePilotWidget.toggle();
```

The custom element emits:

- `engagepilot:ready`
- `engagepilot:open`
- `engagepilot:close`
- `engagepilot:message`


## Verified customer upgrade

The public Agent Service `/widget/session` endpoint creates a guest session. Guest sessions remain read-only.

For stores with authenticated customers, configure `data-identity-bridge-url`. The SDK checks the merchant access token configured by `data-auth-token-storage-key`, calls the merchant backend identity bridge, and swaps the guest/unknown session for a short-lived verified EngagePilot customer session. The merchant backend performs the trusted server-to-server bootstrap, so the EngagePilot connector secret never enters browser code.

For the Django ecommerce integration in this project:

```env
ENGAGEPILOT_AGENT_SERVICE_URL=http://127.0.0.1:8001
ENGAGEPILOT_CONNECTION_ID=YOUR_DJANGO_CONNECTED_SYSTEM_UUID
# ENGAGEPILOT_API_TOKEN already exists and must match the Agent Service connection credential.
```

After verification, customer-scoped capabilities can be routed according to the connection policy, including cart, orders and checkout capabilities.

## Route visibility

The widget hides itself on common authentication/admin routes by default:

- `/login`
- `/register`
- `/forgot-password`
- `/reset-password`
- `/verify-email`
- `/admin` and its child routes

Override the list with `data-exclude-paths`. SPA navigation through `history.pushState` / `replaceState` is observed, so React route changes are handled without a full page reload.


## v0.3.2 identity endpoint fix

The verified-customer identity bridge is now called with an explicit trailing slash. This avoids Django `APPEND_SLASH` redirects on POST requests and prevents signed-in customers from silently falling back to guest mode.
