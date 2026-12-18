# EngagePilot Checkout Handoff

## Files

### NEW
- `app/capabilities/checkout_prepare.py`

### UPDATE / COMPLETE REPLACE
- `app/capabilities/__init__.py`
- `app/connectors/base.py`
- `app/connectors/shopify.py`
- `app/connectors/django_commerce.py`
- `app/services/capability_argument_resolution.py`
- `app/agent_core/nodes.py`
- `app/agent_core/prompts.py`
- `app/services/agent_response.py`

No migration is required. Hybrid confirmation files are not changed.

## Capability

- key: `checkout.prepare`
- implementation: `commerce.checkout.prepare`
- module: `checkout`
- recommended action type: `write`
- risk: `medium`
- execution mode: `customer_confirmation`

This capability never collects card/payment credentials and never places the
order itself. It verifies the confirmed cart snapshot and returns the
commerce platform's HTTPS hosted checkout URL.

## Shopify flow

1. Trusted `cart_reference` is injected from conversation metadata.
2. Resolver reads the live cart before confirmation.
3. Confirmation is built from trusted items/total.
4. After confirmation Shopify cart is read again.
5. Line IDs AND quantities must still match.
6. HTTPS `checkoutUrl` is returned to the customer.
7. Payment/final order completion happens on Shopify checkout.

## Django remote contract

The adapter is included, but the Django ecommerce app must implement:

`POST /api/integrations/engagepilot/capabilities/checkout/prepare/`

Request:
```json
{
  "cart_id": "trusted-cart-id",
  "expected_lines": [
    {"line_id": "trusted-line-id", "quantity": 1}
  ]
}
```

Response must include an HTTPS `checkout_url`. Until this remote endpoint is
implemented and tested, Shopify is the live checkout target.

## DB setup

Create capability definition:
```json
{
  "key": "checkout.prepare",
  "name": "Prepare Checkout",
  "description": "Validate the current cart and prepare a secure hosted checkout handoff.",
  "module_key": "checkout",
  "action_type": "write",
  "risk_level": "medium",
  "default_execution_mode": "customer_confirmation",
  "is_active": true
}
```

Then map it to Shopify connector definition
`8e72a389-031b-4438-82df-f678035e6510` using implementation key
`commerce.checkout.prepare`, sync connection
`f54c483f-1cf1-48dc-8dd4-49d3322104ea`, and ensure the policy is enabled
with `customer_confirmation`.

## Live test

The cart is currently empty after the clear-cart test, so add an item first.
Then send:

`Checkout kar do.`

Expected: `checkout.prepare` + `awaiting_customer_confirmation` and a trusted
cart summary, with no checkout URL yet.

Reply naturally, for example:

`Bilkul, kar dein.`

Expected final result: same run/execution resumes, `completed`, `succeeded`,
`checkout_ready=true`, and the assistant returns an HTTPS Shopify checkout
URL. Do not paste tokens or authorization headers in test results.
