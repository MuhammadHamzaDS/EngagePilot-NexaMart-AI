# EngagePilot Standalone Customer Widget Gateway

## New API endpoints

Base prefix: `/api/v1/widget`

- `GET /config/{connection_id}` — public non-secret widget configuration.
- `POST /session` — create a short-lived guest widget conversation/token.
- `POST /chat` — send a guest/verified customer message using `X-EngagePilot-Customer-Token`.
- `POST /actions/confirm` — confirm the exact currently pending customer action.
- `POST /actions/cancel` — cancel the exact currently pending customer action.

## Local embed

```html
<script
  src="http://127.0.0.1:5500/engagepilot-widget.js"
  data-engagepilot
  data-connection-id="0e526f90-dace-4320-aa05-66b35571bdd7"
  data-bridge-url="http://127.0.0.1:8001/api/v1/widget"
  data-demo="false"
></script>
```

## Guest security

Public browser sessions are intentionally marked:

```text
customer_identity_verified = false
widget_session_mode = guest
```

The AgentRun service exposes only these commerce capabilities to such sessions:

```text
products.search
inventory.check
```

General and RAG routes remain available. Cart, checkout and customer order capabilities require the existing trusted store-backend customer bootstrap before they become available.

## CORS

Local storefront origins already present in `CORS_ALLOWED_ORIGINS` continue to work. Production storefront origins should be added separately:

```env
WIDGET_CORS_ALLOWED_ORIGINS=["https://store.example.com"]
```

Also configure the selected ConnectedSystem setting:

```json
{
  "widget": {
    "enabled": true,
    "allowed_origins": ["https://store.example.com"]
  }
}
```

## Quick API smoke test

### 1. Public config

```powershell
$connectionId = "0e526f90-dace-4320-aa05-66b35571bdd7"
Invoke-RestMethod `
  -Uri "http://127.0.0.1:8001/api/v1/widget/config/$connectionId" `
  -Method GET | ConvertTo-Json -Depth 10
```

### 2. Guest session

```powershell
$sessionBody = @{
  connection_id = $connectionId
  preferred_language = "auto"
  page = @{
    url = "http://localhost:5173/"
    title = "Local Store"
  }
} | ConvertTo-Json -Depth 5

$widgetSession = Invoke-RestMethod `
  -Uri "http://127.0.0.1:8001/api/v1/widget/session" `
  -Method POST `
  -ContentType "application/json" `
  -Body $sessionBody
```

Do not paste the returned customer session token into chat/messages.

### 3. Live product search

```powershell
$widgetHeaders = @{
  "X-EngagePilot-Customer-Token" = $widgetSession.customer_session_token
}

$chatBody = @{
  connection_id = $connectionId
  session_id = $widgetSession.session_id
  message = "what products are available"
} | ConvertTo-Json

Invoke-RestMethod `
  -Uri "http://127.0.0.1:8001/api/v1/widget/chat" `
  -Method POST `
  -Headers $widgetHeaders `
  -ContentType "application/json" `
  -Body $chatBody | ConvertTo-Json -Depth 15
```

### 4. Live stock

Change only the `message` field:

```text
jbl headphone ka current stock kya hy
```

Expected route: `tool`; capability: `inventory.check`.
