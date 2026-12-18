# NexaMart WhatsApp AI Agent — V3 Upgrade (23 November 2026)

**Roman Urdu guide.** Ye tumhare existing `NexaMart-WhatsApp-Agent-Pro` aur Django NexaMart store ke liye **non-destructive upgrade kit** hai. Existing `.env`, Meta/Groq secrets, agent SQLite conversations, PostgreSQL database, customer orders, `app/inbox.py`, `app/worker.py`, Control Center V1 aur startup commands ko overwrite **nahi** karta.

## Features implemented in this code

- WhatsApp `SIGNUP` → name + email → Django email OTP → short secure password-only form → **same Django customer** can login to website; Meta sender linked. New user is not created until OTP and password setup both complete.
- Existing website user `LOGIN` → registered email OTP → securely link the **same existing account**, preserving their website cart/order history.
- Returning linked sender identity resolved from Django `WhatsAppCustomerLink`, no repeated login unless unlinked.
- **COD only** for WhatsApp checkout, even if the website supports other payment methods. Backend `checkout.quote`, idempotent `checkout.place`, explicit `CONFIRM ORDER <code>` preserved.
- **Order-related complaints**: authenticated owned order selection, issue description, confirmation, persistent Django `Ticket`/`TicketMessage`, ticket status and follow-up replies. Django admin retains ticket history. Ticket photos and arbitrary live-human chat are **not** included in this release.
- English, Roman Urdu and common Urdu-script natural phrases. Existing product search, image response, catalog pagination, cart, wishlist, returns, tracking, RAG policy and Control Center hooks are preserved. Unknown/unmapped Urdu constructions are not claimed to be fully covered; Groq optional for non-private unmatched utterances.
- `MASTER_TESTING_LIST.md` holds stable test IDs. New V3 agent tests plus backend Django tests included.

## IMPORTANT: Password security

Customer **does not type their website password in WhatsApp chat**, because chat history and messaging infrastructure can expose it. They do send the six-digit email OTP to the verified NexaMart WhatsApp chat. After successful OTP verification Django sends a **single-use password-setup URL** with token in URL fragment (`#token=`); the fragment is not included in HTTP requests. The form POST creates the real Django user and links the WhatsApp identity. Password is checked by Django validators and stored using `set_password` (hashed). Setup token expires in 15 minutes. Never share real OTPs, password setup links or SMTP credentials in chat/screenshots.

## Step 1: Unzip upgrade ZIP (no code changes yet)

Extract this directory, for example to:

`D:\whatsupp_agent\NexaMart-WhatsApp-V3-Upgrade`

Open **PowerShell in the extracted upgrade directory**. Run a **dry run**:

```powershell
powershell -ExecutionPolicy Bypass -File .\INSTALL_V3_WINDOWS.ps1
```

Expected: `DRY RUN PASSED` and counts. If a `STOP` / `CONFLICT` appears, DO NOT force a replacement; your local code differs from inspected source. Preserve your working agent and send the conflict message (no tokens).

## Step 2: Install upgrade safely

Close **the WhatsApp webhook terminal, background worker and old monitoring dashboard** first. Do not need to delete Django or PostgreSQL. Once dry run is clean:

```powershell
powershell -ExecutionPolicy Bypass -File .\INSTALL_V3_WINDOWS.ps1 -Apply
```

Installer backs up all changed source files under existing agent root `backups\v3_upgrade_<timestamp>`. Existing `.env`, database and Control Center remain. It does not apply DB migrations automatically. It refuses unknown local edits instead of destroying them.

If your folders differ, pass parameters:

```powershell
powershell -ExecutionPolicy Bypass -File .\INSTALL_V3_WINDOWS.ps1 -AgentPath "D:\whatsupp_agent\NexaMart-WhatsApp-Agent-Pro" -DjangoPath "C:\Users\Leovo\OneDrive\Desktop\agent\EngagePilot-NexaMart-Ready\ecommerce-web\backend"
```

## Step 3: Migrate existing Django database

Open a **new** PowerShell terminal:

```powershell
cd "C:\Users\Leovo\OneDrive\Desktop\agent\EngagePilot-NexaMart-Ready\ecommerce-web\backend"
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run engagepilot_integration
.\.venv\Scripts\python.exe manage.py migrate engagepilot_integration
.\.venv\Scripts\python.exe manage.py check
```

**Do not use a reset DB, `flush`, or `migrate zero`.** New migration is only `0003_whatsapp_email_challenge` and adds a new pending-OTP table.

## Step 4: Configure REAL email sending

Existing Django backend's `.env` should be configured using an SMTP account you are authorized to use (example keys only; not actual secrets):

```dotenv
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=smtp.your-provider.example
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_USE_SSL=False
EMAIL_HOST_USER=your-authorized-sender@example.com
EMAIL_HOST_PASSWORD=YOUR_PROVIDER_APP_PASSWORD_OR_API_SECRET
DEFAULT_FROM_EMAIL=NexaMart <your-authorized-sender@example.com>
```

**Do not copy fictitious provider hostname** as real; get exact host, security settings and app password from your actual email service. Never paste credentials into this chat. With SMTP correctly configured, OTP goes to the recipient's real inbox. If SMTP is not configured, the existing Django console email backend is a **development-only** mock: OTP prints to the backend console, NOT to actual inbox. Testing Django's email logic alone is not evidence of real email delivery.

Password URL: local test uses `http://127.0.0.1:8001/api/integrations/engagepilot/whatsapp/password-setup/` which is reachable only on the local computer. For real customers, expose **only a trusted HTTPS-hosted password setup route** via your domain and configure:

```dotenv
NEXAMART_PUBLIC_PASSWORD_ORIGIN=https://your-authorized-store-domain.example
```

DO NOT point this setting to the ngrok tunnel exposing agent port 8002. For public launch use HTTPS, proxy security headers, DNS controls, shared rate-limit cache and regular security review. Do not expose private service-authenticated commerce APIs on the public Internet.

## Step 5: Offline tests

Agent terminal:

```powershell
cd "D:\whatsupp_agent\NexaMart-WhatsApp-Agent-Pro"
.\.venv\Scripts\python.exe -m pytest -q tests
```

Django terminal (requires isolated test PostgreSQL DB and test DB permission):

```powershell
cd "C:\Users\Leovo\OneDrive\Desktop\agent\EngagePilot-NexaMart-Ready\ecommerce-web\backend"
.\.venv\Scripts\python.exe manage.py test apps.engagepilot_integration.test_whatsapp_signup_v3
```

In build environment **116 offline agent tests passed** using mocked Django HTTP contracts. The *Django* test file is included but was **not run here** because this environment lacks Django/PostgreSQL runtime. You must run Django migrations and tests on your PC before a live WhatsApp claim.

## Step 6: Startup order — when ready

1. PostgreSQL Running (Windows service).
2. Django backend (normally port **8001**) and React storefront (**5173**).
3. Agent webhook port **8002** via `RUN_WEBHOOK.cmd`.
4. Background agent via `RUN_WORKER.cmd`.
5. ngrok tunnel pointing to **8002**, Meta verified webhook `/webhook`.
6. Control Center via `RUN_CONTROL_CENTER.cmd` on **8003**. **Stop old `RUN_MONITOR.cmd` first**; both cannot share 8003.
7. Send `SIGNUP` or `LOGIN` from authorized Meta test WhatsApp recipient. See `MASTER_TESTING_LIST.md` for end-to-end tests, `CONFIRM ORDER` only for test orders.

## Honest limits / follow-up work

- Production SMTP, HTTPS/domain, live Meta WhatsApp delivery, PostgreSQL migrations and end-to-end shopping **require verification on your Windows PC**; no live credentials are included.
- Inbound WhatsApp media and voice notes are not supported by this upgrade (text complaints only). Admin tickets are saved in Django backend and visible through existing Django Ticket admin; Control Center's standalone dedicated ticket-management screen is a later UI enhancement.
- Full free-form multilingual understanding requires more comprehensive testing and possibly additional language adaptation; this release covers tested rules + optional Groq intent classification. Do not treat automated mocks as proof of actual WhatsApp delivery.
- COD **alone** is exposed by this WhatsApp agent; the underlying website payment settings are intentionally unchanged.
- Existing human takeover/monitoring comes from your earlier Control Center package; this upgrade does not overwrite or re-install it.

## Files

- `INSTALL_V3_WINDOWS.ps1` + `apply_v3.py`: dry-run/backup/upgrade of existing folders.
- `payload/`: changed agent modules + Django signup/migration files.
- `FULL_SOURCE/`: copy of the complete inspected agent V3 project for audit/reference, including a compatible Django source snapshot. **Do not replace your running NexaMart website with this reference snapshot.**
- `MASTER_TESTING_LIST.md`: living test inventory with IDs, phrases and expected actions.
