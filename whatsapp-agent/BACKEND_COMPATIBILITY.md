# NexaMart integration compatibility

The recovered 21 November 2026-era `EngagePilot_Phase1_Checkout_Updated.zip` contains the specific endpoints used here. This project reuses the Django `apps.engagepilot_integration` module. The reference copy is under `reference_store/ecommerce-web`; its original media directory was omitted, and no .env, database backup, venv or node_modules are distributed. Continue to use the actual user's existing media, database and environment.

## Required routes (prefix `/api/integrations/engagepilot/`)

- GET `health/`
- POST `whatsapp/identity/`, `whatsapp/bind/`; authenticated website link-code/status/unlink endpoints
- POST `capabilities/products/search/`, `capabilities/inventory/check/`
- POST `capabilities/cart/{get,add-item,remove-item,update-quantity,clear}/`
- POST `capabilities/orders/{list,resolve,cancel}/`
- POST `capabilities/customer/action/` with allowlisted `addresses.list`, `addresses.add`, `shipping.methods`, `checkout.quote`, `checkout.place`, `wishlist.*`, `shipments.track`, `tickets.*`, `returns.*`.
- GET `/api/store-settings/` public settings.

## If current NexaMart does not have these endpoints

Do not overwrite your old folder or reset PostgreSQL. Compare current `apps/engagepilot_integration/` and frontend Account page against the reference, or first create a separate copy of the reference and use a test database. The matching version includes Django migration `apps/engagepilot_integration/migrations/0001_whatsapp_checkout.py` with the link/session and checkout receipt tables. Do not blindly copy migrations into a different migration history. Make database backup, review differences, and test on a separate database before using the existing database. For current matching revision run from the existing backend folder:

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py showmigrations engagepilot_integration
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py test apps.engagepilot_integration --verbosity 2
```

The Django test runner must be allowed to create a separate test database; do not run integration test fixtures against production. The reference source includes existing Django tests for account link, cross-account denial, checkout confirmation snapshot and idempotency. These Django runtime tests are **not executed** in the build environment. Do not use the entire reference as an in-place replacement for a newer customized store. Existing setup and original database must be preserved. If switching from the old EngagePilot WhatsApp adapter, point the Meta webhook at just one receiver for the phone number and keep unsolicited notification settings off until reviewed.

## Professional lifecycle extension

New optional lifecycle APIs: `/api/integrations/engagepilot/whatsapp/lifecycle/{pending,event,ack}/`. New migration `0002_whatsapp_lifecycle.py` depends on the recovered `0001_whatsapp_checkout.py`. The dedicated `NEXAMART_WHATSAPP_LIFECYCLE_ENABLED` flag is false by default. The new `NEXAMART_WHATSAPP_PHONE_ID` setting binds the feed to the intended Meta phone-number ID. The legacy notification sender remains separate and should be disabled for this phone. Run the protected source patch in dry-run mode first; `PROFESSIONAL_GUIDE.md` gives isolated test and migration steps. Existing DB tests plus new actual-HTTP checkout and lifecycle tests are included but not executed here.
