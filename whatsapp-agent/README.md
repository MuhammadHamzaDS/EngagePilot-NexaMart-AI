# V3 IMPORTANT UPDATE (23 November 2026)

**Read `README_V3.md` first.** The older V1/V2 instructions below are kept only for background. V3 WhatsApp checkout now offers **Cash on Delivery only**; bank transfer examples below do not apply to V3. New `SIGNUP`, `LOGIN` email OTP and Django order complaints are covered in `README_V3.md` and `MASTER_TESTING_LIST.md`.

---

# NexaMart WhatsApp AI Agent — Professional FYP Edition

Independent WhatsApp service for your existing NexaMart Django + PostgreSQL ecommerce store. No new fake catalog, cart, orders or customer database. The agent has its own local SQLite inbox and conversation state; store operations go through your existing NexaMart REST APIs. EngagePilot FastAPI is not required for this agent's inbound shopping flow. The existing Django integration is reused.

## Status

35 automated tests passed in the build environment using HTTP contract doubles and FastAPI's real test client. The Django source recovered from your previously saved `EngagePilot_Phase1_Checkout_Updated.zip` was inspected for request/response compatibility. The included reference store has the original Django integration tests, new lifecycle tests, and a real HTTP checkout test for PostgreSQL. Read `PROFESSIONAL_GUIDE.md` first. A real PostgreSQL/Meta/Groq run was not possible here: the build environment does not have Django or PostgreSQL, and your live credentials are not available. This is a locally testable integration candidate, NOT a claim of live/production verification.

## 1 — Windows setup (keep your old NexaMart project)

Extract this ZIP to a NEW folder, then open PowerShell in `NexaMart-WhatsApp-Agent-Pro`.

```powershell
powershell -ExecutionPolicy Bypass -File .\SETUP_WINDOWS.ps1
```

This creates `.venv`, installs dependencies, copies `.env.example` to `.env` only if missing, and runs the offline test suite. Python 3.13 is recommended (same version tested). No secrets are included. If `py -3.13` is not available, install Python 3.13 or create `.venv` using your working Python command first.

## 2 — Connect your EXISTING NexaMart

Use your existing working Django backend and PostgreSQL database. Your previous setup used Django port 8001 and storefront port 5173; verify this on your PC. For example:

```powershell
# From agent folder; change the path if you moved your project.
.\.venv\Scripts\python.exe -m scripts.import_store_config "C:\Users\Leovo\OneDrive\Desktop\agent\EngagePilot-NexaMart-Ready\ecommerce-web\backend"
```

The script copies only the existing integration token and connection UUID from the backend `.env` into the agent's own `.env`, without displaying them. It does not modify the backend. Alternatively edit `.env` locally and set `NEXAMART_TOKEN` equal to Django's `ENGAGEPILOT_API_TOKEN`, and `NEXAMART_CONNECTION_ID` equal to `ENGAGEPILOT_CONNECTION_ID`. Keep the shared service credential secret; it is privileged. Never expose the backend integration directly to the public internet.

- Set `NEXAMART_URL` to your real Django HTTP/HTTPS base URL. Do not use the React URL or EngagePilot agent URL.
- Set `NEXAMART_ACCOUNT_URL` to your NexaMart Account page; public HTTPS URL is required for real customers. localhost only works on your own PC.
- Existing backend must have the WhatsApp linking and direct checkout APIs from the recovered checkout update. See `BACKEND_COMPATIBILITY.md`. Do not replace your database or original project to resolve missing APIs.
- Disable duplicate inbound WhatsApp handling for the same sender number in existing EngagePilot, if configured. Keep `ENGAGEPILOT_WHATSAPP_NOTIFY_ENABLED=false` for initial standalone testing; otherwise the old notification service may send a second message. Do not change the original setting until you understand which service handles notifications.

Start your usual PostgreSQL, Django and storefront services. No new database is required for the store. Agent SQLite file is created automatically under `data/`.

## 3 — Configure official Meta WhatsApp Cloud API

In your authorized Meta app dashboard, configure the business WhatsApp product and test sender. Use the test recipient registered in the dashboard. Meta's exact dashboard labels may vary. Follow the official webhook docs: https://developers.facebook.com/docs/graph-api/webhooks/getting-started/ .

Set these in the agent `.env` locally:

| Field | Meaning |
|---|---|
| `WHATSAPP_PHONE_NUMBER_ID` | Meta API setup sender phone number ID (not your business phone number or WABA ID) |
| `WHATSAPP_ACCESS_TOKEN` | Your authorized Meta Cloud API access token |
| `META_APP_SECRET` | App secret, used to validate inbound signatures |
| `WHATSAPP_VERIFY_TOKEN` | Private random string you choose; same in dashboard and .env |
| `WHATSAPP_GRAPH_VERSION` | Graph API version supported by your Meta app (example `v26.0`; verify in dashboard) |
| `GROQ_API_KEY` and `GROQ_MODEL` | Optional, both required to enable natural-language fallback classification. Use a model actually available in your Groq account. Without these, deterministic English/Roman Urdu commands work. |

Do not paste secrets in chat, log files, screenshots or Git. Only authorized business account administrators should set up the business app. Default routing uses no external LLM. If you enable Groq, unmatched top-level messages may be sent to Groq; obtain appropriate customer notice/permission before use. Checkout slots, link codes and support details bypass the LLM.

## 4 — Test store connection before starting WhatsApp

```powershell
.\.venv\Scripts\python.exe -m scripts.check_connection
```

This does read-only health, search and identity endpoint checks. If 401: check token. If 403: check configured UUID. If 404: verify port, integration prefix and backend revision. If 429: check rate limit. It will not place an order.

Optional LOCAL console (test database and dedicated test customer ONLY; actions go to the real configured store):

```powershell
.\.venv\Scripts\python.exe -m scripts.console
```

Enter TEST then your authorized test recipient's WhatsApp digits (country code, no `+`). Link with a fresh code generated from the test customer's website Account page. Do not use a production customer's identity. No messages are sent to WhatsApp in console mode.

## 5 — Start the service

Two separate terminals, both in the agent root:

```powershell
.\RUN_WEBHOOK.cmd
```

```powershell
.\RUN_WORKER.cmd
```

Local webhook is `http://127.0.0.1:8002/webhook` and health is `http://127.0.0.1:8002/health`. Use a public HTTPS reverse proxy or authorized HTTPS tunnel to **only** the webhook service port 8002 during testing. In Meta dashboard set the callback to `https://YOUR-TUNNEL-HOST/webhook`, enter the verify token, verify and subscribe to the `messages` field for your authorized WhatsApp Business Account. Do not expose PostgreSQL, Django admin or .env. The service acknowledges validated inbound messages only after writing them to SQLite. The separate worker handles them and submits replies. Use one worker per database; do not replicate SQLite across machines.

## 6 — Live end-to-end smoke test (your machine)

1. From the Meta-authorized test recipient, send `hi`, then `search JBL` and `details 1`. Check that the listed product/price is really in your store.
2. While signed in as a dedicated test customer, go to Account → Connect WhatsApp → Generate Secure Link Code. Send `LINK <your one-time code>` to the business test number. Do not share the code with anyone else.
3. Send `add JBL headphones` (or select result number). If products match ambiguously, select one; send `show cart`. Verify same cart on the website.
4. Send `checkout`. Choose a saved address, or enter each delivery field one by one. Review and intentionally save the new address. Choose delivery method and payment method from NexaMart's live options.
5. Verify every item, quantity, address, delivery fee, payment and total. Send the exact `CONFIRM ORDER <code>` shown in the final message. Use your test database: this is a REAL order operation, not simulation.
6. Verify actual order number and status in Django admin and the customer's website order history. Check inventory and cart after the transaction. Do not assume confirmed status is the same as paid; the agent returns the backend status. Bank transfer remains pending until actual store payment verification.
7. Repeat the same confirmation, then `my orders`. Verify no second order exists. Check cancellation using a separate confirmed test order, ticket creation, and return request on a delivered test order. Unlink via website. Verify `show cart` then requires re-linking.
8. Restart both agent terminals during a checkout before confirmation and verify state persists. Inspect inbox counts with `python -m scripts.inbox_status` from the virtual environment. If `processing`, `sending` or `delivery_uncertain` remains, investigate the store/Meta outcome before repeating a write; intentionally no blind replay of ambiguous cart/ticket writes.

## Commands and conversation examples

| Command | Action |
|---|---|
| `search headphones under 8000` | Live product search and maximum price filter |
| `details 1` | Description/price/stock and relative image URL converted to store URL |
| `stock JBL headphones` | Live inventory check |
| `add 2 JBL headphones` | Add quantity, disambiguate variants |
| `show cart` | Same verified customer's website cart |
| `quantity 1 2` | Set cart line 1 to quantity 2 |
| `remove 1`, `clear cart` | Remove one line or explicitly confirm clear |
| `checkout` / `muje order karna ha` | State-driven checkout |
| `my orders`, `status ORD-...`, `track ORD-...` | Order history/status/shipment |
| `cancel order ORD-...` | Ask to confirm owned-order cancellation |
| `wishlist`, `wishlist add JBL headphones`, `wishlist remove JBL headphones` | Wishlist CRUD (list/add/remove) |
| `support`, `tickets` | Confirm and create an actual support ticket, list tickets |
| `return`, `returns` | Guided one-item return request and history (not automatic refunds) |
| `return policy`, `payment methods` | Approved policy retrieval or live public settings |
| `STOP` | Exit pending flow; does not undo earlier changes or an already placed order |

New address flow: recipient → city → complete address → optional landmark → province → postal code → country → phone number (SAME supported) → review & SAVE ADDRESS → shipping → payment → final summary → unique confirmation. Saved addresses bypass already-known fields. `show cart` and policy requests can interrupt checkout without losing state. `EDIT ADDRESS` before final confirmation restarts address collection. Use `STOP` to restart other choices.

## Architecture

WhatsApp customer → Meta Cloud API → HMAC-validated FastAPI webhook → durable SQLite inbox → single worker → state machine + optional Groq intent classifier → allowlisted NexaMart REST connector → existing Django services/PostgreSQL → real result → WhatsApp.

- `app/main.py`, `whatsapp.py`: webhook verification, signature validation, sender-number checking, replies.
- `app/inbox.py`, `worker.py`: persistent inbox, deduplication, session state and worker.
- `app/engine.py`, `router.py`: checkout state machine, explicit intents, confirmation gates.
- `app/store.py`: verified identity and real NexaMart API adapter.
- `app/policy.py`, `policies/`: approved paragraph retrieval, live settings fallback.
- `tests/`: offline automated integration-contract and security tests.
- `reference_store/ecommerce-web/`: compatible recovered store code (no user DB, env or media included). Reference only, don't overwrite your store blindly.

## Limits and production checklist

- No unverified guest checkout: customers must first securely link a NexaMart account. Product browsing is public.
- Text commands, eligible checkout confirmation buttons and opt-in lifecycle notifications are implemented. Voice notes, media input, online payment gateway capture, multi-item returns in one turn, automatic refund disbursement, full multilingual generative chat and live human-agent takeover are not implemented. Human escalation means a real support ticket. Bank transfer links to the authenticated NexaMart payment page; NexaMart staff must verify payment proof. Notifications require the new backend migration, consent and an approved utility template.
- Approval-controlled policy files must be provided by store owner. Do not invent return, delivery or refund rules.
- This uses existing privileged integration token inside a trusted local service; before public launch, isolate backend networking and use a dedicated least-privilege credential/bridge, strengthen rate limits, confirm one-time link handling with concurrent DB tests, encrypt data at rest, validate retention/deletion policy, add comprehensive audit controls, verify provider receipt reconciliation and approved templates, and run load tests. The local SQLite file contains phone IDs and checkout details. Do not upload or share it. Protect its folder permissions and securely delete test data after testing. The reference source is not a substitute for backed-up production data.
- WhatsApp delivery may fail; a crash during a non-idempotent write may leave an uncertain state. Worker startup automatically recovers only checkout confirmations that have persisted idempotency keys; other interrupted writes are not automatically repeated. Never claim a failed/unverified action succeeded. The backend's order receipt idempotency key allows repeat of the exact same confirmation safely; other ambiguous writes require checking store state before retry.
- Run live testing before exposing to real customers. This project is a functional development version, not a certified production release.
