# Verification report — Professional FYP edition

## Executed in the current build environment

| Check | Result | Scope |
|---|---|---|
| `python -m pytest -q` | **35 passed, 0 failures** | HTTP contract doubles, FastAPI TestClient and real SQLite persistence |
| Python syntax validation | **377 files parsed** | Both agent and included Django source, not dependency/runtime validation |
| Backend patch dry run | **Passed** | Matching recovered baseline identified, no changes |
| Backend patch apply + rerun | **Passed** | Disposable source copy, backups created, second pass detects files already current |
| Merchant monitor | **Passed** | Actual loopback HTTP GET `/` and `/metrics`, empty DB metrics checked |

Test coverage includes full saved/new-address checkout, price/cart change rejection, return/support, wishlist, stock, cancellation, consent, customer isolation, revocation and private reply suppression, signed webhook, message deduplication, ambiguous send handling, explicit 429 retry, idempotent order recovery, notification durable enqueue/ack and opt-out, template and button request contracts, delivery receipt ordering, payment handoff and retention.

## Not executed / deployment release gates

| Gate | Status | Required method |
|---|---|---|
| Django runtime checks and migrations | Not run | Isolated environment with backend dependencies |
| Actual PostgreSQL transaction results | Not run | `VERIFY_POSTGRES_WINDOWS.ps1` or CI using disposable PostgreSQL test DB |
| Real agent-to-Django HTTP checkout | Test included, not run | `AgentRealHTTPTests` runs through real local HTTP and test database |
| Meta Graph API access, webhook subscription and delivery | Not run | Authorized business app, test sender and recipient; `scripts.verify_live` + real phone |
| Meta utility template delivery | Not run | Approved template, opt-in and real phone receipt |
| Windows scripts, production load/security review | Not run | Actual Windows machine, planned staging deployment |

The build container lacks Django, DRF, psycopg and a PostgreSQL server; previous dependency-install attempt returned no available package distribution. It cannot access the user's local database or Meta credentials. Passing agent tests is not proof of live order creation or message delivery. No live orders, payments or external messages were placed during this work. The included Django tests are source-reviewed test candidates, not confirmed runtime passes. No production databases or user source files modified.

## Repeatability

Run `SETUP_WINDOWS.ps1`; `python -m pytest -q`; follow `PROFESSIONAL_GUIDE.md`. `TEST_OUTPUT.txt` and `SYNTAX_OUTPUT.txt` contain actual run summaries. Use `DEMO_ACCEPTANCE.md` as live acceptance checklist.
