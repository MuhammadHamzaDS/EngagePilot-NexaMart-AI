# NexaMart WhatsApp AI — Professional FYP edition

Build: 21 November 2026. Standalone agent, existing store retained. **Read this first.**

## Release evidence (do not confuse tests with live delivery)

- Agent test suite: 35 tests passed with HTTP contract doubles, actual FastAPI test client and SQLite persistence.
- Actual Django and PostgreSQL integration tests: included but NOT run in the build environment. `VERIFY_POSTGRES_WINDOWS.ps1` and GitHub Actions automate the gate. Dependencies/database are not available here.
- Live Meta delivery and approved utility templates: NOT verified. Need an authorized Meta test sender/recipient and public HTTPS webhook. Graph preflight is read-only, and a real test phone is needed to prove delivery.
- No voice input in this release. No card payment gateway or automated refund disbursement; NexaMart supports COD and bank transfer. Bank transfer opens its existing authenticated payment route and remains unpaid until verified by staff. Return/refund requests are reviewed by staff.

## What is new

- Durable inbox and lifecycle outbox, bounded exponential retry on explicit 429/connect failure. An ambiguous network response is flagged for review rather than blindly duplicated.
- Confirmed checkout recovery after process crash using the previously issued backend idempotency key. Other uncertain commerce writes are never blindly replayed.
- Account identity checked before private queued replies are dispatched. Existing account-link code is consumed under a database row lock.
- One-click WhatsApp confirmation/edit/cancel for final summaries within the interactive message size limit; text fallback for longer summaries.
- New Django order-created, order-status and payment-status transition outbox, consent and ownership rechecked before delivery; stale status events suppressed. No historical backfill. Shipment updates reflected when stored order status changes. Existing Meta integration can remain disabled.
- Local dark-teal merchant operations dashboard, queue counts, observed provider delivery receipts, worker heartbeat and uncertain delivery review.
- Daily operations: periodic lifecycle polling, due-job retries and scheduled local payload cleanup (30-day inactive session retention; IDs retained for deduplication). This is not a full data-erasure policy.
- Automated source patch check with backup; no blind overwrite, no production DB changes by patch script. Isolated PostgreSQL CI and real Django HTTP checkout test.

## 1. Install agent

Extract into a NEW directory. Open PowerShell there. Keep the original project and database.

```powershell
powershell -ExecutionPolicy Bypass -File .\SETUP_WINDOWS.ps1
```

## 2. Connect existing NexaMart and review the patch

Use your existing backend location (adjust only if moved):

```powershell
$backend = 'C:\Users\Leovo\OneDrive\Desktop\agent\EngagePilot-NexaMart-Ready\ecommerce-web\backend'
.\.venv\Scripts\python.exe -m scripts.import_store_config "$backend"
.\.venv\Scripts\python.exe -m scripts.apply_backend_patch "$backend"
```

The second command is dry-run. A conflict means your store revision differs from the included baseline. Do not override your source with the reference. Review/merge changes and preserve migrations, customer data and media. The new migration is `engagepilot_integration/0002_whatsapp_lifecycle.py` and expects `0001_whatsapp_checkout.py` in your migration history. New users who have an older backend without direct checkout/link APIs must first reconcile the matching reference revision.

## 3. Real database release gate (before using new features on the original store)

Create a dedicated PostgreSQL **test-only** login with CREATEDB permission, without production data access. Set `DB_USER` and `DB_PASSWORD` in a fresh test PowerShell session (privately; never paste secrets into chat or save them in source). The script overrides DB_NAME to `nexamart_agent_ci`; Django creates an isolated `test_nexamart_agent_ci` database. Use a dedicated PostgreSQL test server if possible. `DB_HOST` and `DB_PORT` default to local 5432. Do not run against production. For example, set DB_USER privately and use the password securely from your local environment. Then:

```powershell
powershell -ExecutionPolicy Bypass -File .\VERIFY_POSTGRES_WINDOWS.ps1
```

This installs both backend and agent dependencies in `.integration-venv`, runs Django checks and database integration tests. The new `AgentRealHTTPTests` goes through a real Django HTTP server, actual connector, address/shipping/payment checkout, database order, stock deduction, cart clearing and duplicate confirmation. Do not declare the gate passed if dependency installation, database creation, or any test fails. `.github/workflows/verify.yml` can run the equivalent isolated PostgreSQL checks in a repository you own.

## 4. Apply reviewed patch only after test gate

Back up your existing source and PostgreSQL database using your usual backup procedure first. Then from agent directory:

```powershell
.\.venv\Scripts\python.exe -m scripts.apply_backend_patch "$backend" --apply
Push-Location "$backend"
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py showmigrations engagepilot_integration
.\.venv\Scripts\python.exe manage.py migrate
Pop-Location
```

The patch script preserves original changed files under `backups/`. Migration changes database schema; test it before touching the existing store. Use your backend's actual virtual environment. If migration history differs, stop and reconcile, never wipe PostgreSQL. New environment settings are off by default. Start your existing NexaMart Django (usually 8001), frontend (5173) and PostgreSQL as before. EngagePilot agent is not needed for the standalone WhatsApp route.

## 5. Meta live verification and notifications

Configure `.env` using README, with your authorized Meta app, Graph API version, phone number ID, verify token and token. Use public HTTPS for production customer account/payment URLs. Do not send messages to users without consent. Only expose the webhook port through HTTPS, never the database, dashboard, backend private integration or admin.

Start only the webhook/worker for this phone number, no second EngagePilot WhatsApp receiver. Initially keep the lifecycle template blank; start with:

```powershell
powershell -ExecutionPolicy Bypass -File .\RUN_ALL_WINDOWS.ps1
```

Agent webhook: `http://127.0.0.1:8002/webhook`. Monitor: `http://127.0.0.1:8003` (local only). Verify Meta public HTTPS webhook subscription in app dashboard. Then run:

```powershell
.\.venv\Scripts\python.exe -m scripts.verify_live
```

This verifies live connector/read-only routes, Meta sender authorization and local webhook challenge. Optional `--test-sender` checks linked test account cart and orders with no writes. A passing preflight is not proof of message delivery. Send a real test message from the permitted test phone; see `DEMO_ACCEPTANCE.md`.

### Turn on automatic notifications only after live tests

1. Create and obtain approval for a Meta utility template with TWO body text parameters, e.g. `NexaMart order {{1}}: {{2}}.` (approval is not guaranteed). Choose exact name and language in your Meta dashboard.
2. Agent `.env`: `WHATSAPP_LIFECYCLE_TEMPLATE=<approved name>`, `WHATSAPP_TEMPLATE_LANGUAGE=<approved locale>`.
3. Existing backend `.env`: `NEXAMART_WHATSAPP_LIFECYCLE_ENABLED=True`, `NEXAMART_WHATSAPP_PHONE_ID=<same Meta PHONE NUMBER ID>`. Keep old `ENGAGEPILOT_WHATSAPP_NOTIFY_ENABLED=False` to avoid duplicate legacy notifications.
4. Restart Django, webhook and worker. Generate a fresh link code with notification opt-in on the test customer's Account page. Send `LINK <code>`. Create a test order, then update the test order to Confirmed/Shipped/Delivered in admin, verify template receipt. Payment updates follow actual NexaMart payment status changes. Unlinking or opting out prevents future queued lifecycle messages; changes after final consent check may race with submission, as with any external delivery.
5. Observe status counts in monitor. `sent` is API submission only; `delivered` / `read` are provider receipt events. Receipts are observed for the configured sender, not necessarily all correlated to this worker. Unknown outcome requires operator review. Do not repeatedly resend a payment/order notification.

## Production gate (not certified production-ready)

One worker per agent SQLite DB; a local development architecture. To scale across multiple processes/machines, move queue/session state to shared transactional PostgreSQL/Redis with leases, tenant isolation and concurrency/load tests. Use scoped service credentials (current connector token is privileged), network isolation, TLS, encrypted volumes, secret rotation, data-retention/erasure processes, actual consent review, backups, operational alerting, observability and security assessment. Add official payment gateway only after merchant onboarding and verified payment webhooks. Do not advertise voice, automatic refunds or gateway capture as shipped.
