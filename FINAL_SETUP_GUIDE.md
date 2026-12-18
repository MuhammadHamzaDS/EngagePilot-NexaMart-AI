# EngagePilot AI + NexaMart: Local Integration Package

**Prepared:** 19 November 2026  
**Target:** Existing Windows installation with PostgreSQL, Python, Node.js, EngagePilot FastAPI, NexaMart Django, and two React/Vite UIs.

## What changed in this package

- Reuses your existing `nexamart` organization and existing `django-commerce` definition rather than trying to register a duplicate organization with `/api/v1/auth/register/`.
- Local trusted `python -m scripts.setup_nexamart` adds or verifies an owner for the existing organization, registers/reuses a Django Commerce connection, saves its private service token with EngagePilot encryption, and registers the existing product/cart/order/customer-action capability handlers and policies. **It does not circumvent the FastAPI login token requirement.**
- Prevents a different owner from silently taking control of an already-owned NexaMart organization, and requires the existing user's password.
- Sets NexaMart Django connection ID, Django-to-FastAPI URL, storefront public connection ID and dashboard organization ID in local `.env`/`.env.local` files. Never places connector tokens in the browser.
- Removes the storefront's old hardcoded connection UUID. Loads the standalone widget from storefront `/engagepilot-widget.js` (without requiring a separate port 8010 server).
- Corrects **port mapping**: FastAPI `8000`; Django `8001`; NexaMart frontend `5173`; owner dashboard `5174`, including CORS allowlists.
- Adds deterministic, same-origin, allowlisted navigation intents (`open product page`, `home page par jana hai`, `show me cart page`, etc.). Store-data-changing requests are still sent to the AI agent and protected by verified customer identity and confirmation policies.
- Corrects the `requirements.txt` encoding from UTF-16 to standard UTF-8.
- Restricts private organization reads and writes and platform registry mutations to authenticated/authorized accounts.
- Includes local integration and security smoke tests.

## Before installing

Place both folders side-by-side, as delivered:

```text
EngagePilot-NexaMart-Ready/
  EngagePilot-AI/
    agent-service/
    owner-dashboard/
    customer-widget/
  ecommerce-web/
    backend/
    frontend/
  SETUP_WINDOWS.ps1
  RUN_WINDOWS.cmd
  CHECK_CONNECTION_WINDOWS.ps1
```

**Important: `.env` was deliberately excluded from the downloadable package** because these files contain API keys and database passwords. Keep backups of your existing environment configuration and local databases. Copy your **existing working** files to:

- `EngagePilot-AI/agent-service/.env` — must include `DATABASE_URL`, `CREDENTIAL_ENCRYPTION_KEY`, `JWT_SECRET_KEY` and your real LLM API key(s).
- `ecommerce-web/backend/.env` — must include working Django PostgreSQL settings and a real `SECRET_KEY`.

If these files do not exist yet, copy each `.env.example` to `.env` and supply the correct private values. Do NOT share these files or their values in chat or commit them to Git. Reusing your **original** FastAPI encryption/JWT keys preserves decryptability and valid sessions of the original database.

Make a PostgreSQL backup before running migrations. The script attempts to preserve existing records but cannot protect against incompatible or corrupted local databases.

## One-time Windows setup

Open **PowerShell** in the package's top folder and run:

```powershell
powershell -ExecutionPolicy Bypass -File ".\SETUP_WINDOWS.ps1"
```

The script installs Python/npm dependencies into local environments, runs Alembic and Django migrations, then asks for an EngagePilot owner email and password without printing the password. It connects to the **existing** organization and sets up capability definitions, policies and credentials.

If your Python virtual environments and dependencies are **already installed** and migrations were previously applied, you can skip dependency installation, enter `EngagePilot-AI/agent-service` in PowerShell and run just:

```powershell
python -m scripts.setup_nexamart --skip-verify
```

Use your venv Python (`.\.venv\Scripts\python.exe`) if `python` does not point to the right installation. You may pass `--backend "D:\Engage Pilot\ecommerce-web\backend"` if the folders are not placed side-by-side.

The script is safe to rerun and does not create a second NexaMart organization. It enables the customer actions registered for this Django connector; high-risk customer writes still require confirmation. Stock updates intentionally remain **disabled** until an owner explicitly enables the owner-approval policy.

**Never delete the original PostgreSQL database** to fix an authentication error. Registration in the browser creates a new organization; for your **existing** `nexamart` organization, use the owner created by the setup script and sign in through `/auth/login/` or the dashboard.

## Start all four services

Double-click `RUN_WINDOWS.cmd` (or run it from PowerShell):

```powershell
.\RUN_WINDOWS.cmd
```

Open:

| Service | URL |
|---|---|
| FastAPI health/docs | http://127.0.0.1:8000/docs |
| NexaMart Django backend | http://127.0.0.1:8001 |
| NexaMart customer website | http://127.0.0.1:5173 |
| EngagePilot owner dashboard | http://127.0.0.1:5174 |

Sign in to the **EngagePilot dashboard** with the owner email and password supplied during setup. In a new PowerShell terminal (top-level folder), verify the connection:

```powershell
powershell -ExecutionPolicy Bypass -File ".\CHECK_CONNECTION_WINDOWS.ps1"
```

Expected result includes `verified`. If `failed`, check that Django is running on `8001`, and restart Django after `.env` is updated. Verify that the connector token matches in Django and encrypted credentials (the setup script keeps them aligned).

## Browser smoke test

1. Visit `http://127.0.0.1:5173`. The EngagePilot widget should display (if configured and its `connection_id` is valid).
2. As a guest, ask **“Search JBL headphones”** and **“Check stock”**. The product and inventory capability mappings should be available once the connection is verified.
3. Log into NexaMart as a **customer**. Re-open the widget and ask **“Show my cart”**, then **“Add the first product to my cart”**. The existing customer identity bridge must return a verified session first.
4. Ask **“Open products page”**. The widget navigates to `/products`, locally and without calling an arbitrary remote URL.
5. In the owner dashboard, upload real return/shipping policy documents to the **knowledge base** and wait for the embedding/indexing worker before testing RAG answers. Do not expect invented policy text to be returned as if it came from NexaMart.

## Existing architecture kept

FastAPI: LangGraph / Groq routing, registry, encrypted connector credential storage, confirmation policies, owner authentication, RAG. Django: product and inventory search, customer cart/order/checkout, wishlist, addresses, coupons, shipments, returns, tickets and verified customer identity bridge. React storefront: independent ecommerce UI. Customer widget: standalone Shadow DOM SDK.

## Verification performed in the delivery environment

- `python -m compileall` for both Python code trees: **passed**.
- `node --check` for widget SDK and frontend loader: **passed**.
- Four local setup/safety tests: **passed**.
- Seven widget navigation intent checks: **passed**.
- ZIP archive integrity and secret exclusion checked in the delivery environment.

### NOT verified here

No access to your running Windows PostgreSQL databases, actual Django users, Groq/Cohere service keys, or live HTTP services. Therefore **end-to-end conversation, connector verification, checkout/order writes, RAG ingestion, npm production builds, and Django database tests remain unverified**. The package is a **patched integration candidate**, not a certification that every business action already works in your own machine. Follow the smoke test above and inspect runtime logs for any remaining environment-specific errors.

### Safety / deployment limitations

Local loopback HTTP flags (`DEBUG`, `ALLOW_PRIVATE_CONNECTOR_HOSTS`, `ALLOW_INSECURE_CONNECTOR_HTTP`) are set by the setup script **only for local development**. Before deploying publicly, turn them off, use HTTPS, set exact CORS origins, provide real secrets, review capability policies, and do not expose development databases. Database passwords and connector keys must stay in server-side `.env` only. The Windows scripts expect ordinary local installations, not a Docker production setup.
