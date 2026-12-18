# FYP demo: investment-oriented acceptance checklist

Show business value using measured evidence rather than exaggerated claims. Use ONLY a dedicated test store/database and authorized WhatsApp test recipient. No real customer details or API keys on screen.

| Sequence | Demo | Evidence required |
|---|---|---|
| 1 | Startup and health | Backend & agent health; monitor worker active |
| 2 | Search / compare actual products | Catalog matches website; exact price and stock |
| 3 | Secure linkage | One-time code on test account; unlinked private cart denied |
| 4 | Add, update, remove & show cart | Website reflects same cart |
| 5 | New address checkout | One question at a time; real shipping and payment options |
| 6 | Quote / no consent | Show final total; reply `yes` instead of exact confirmation; no DB order |
| 7 | Actual confirmation | Click confirm or send code; actual order ID from DB, stock deducted, cart cleared |
| 8 | Duplicate and recovery | Same code again, single order; restart worker mid-flow, no duplicate |
| 9 | Order lifecycle | Admin changes order status; opted-in phone receives approved utility template; monitor receipt |
| 10 | Support | Real ticket ID, order tracking, return request, policy answer |
| 11 | Access revoked | Unlink account; private cart/records no longer accessible |
| 12 | Failure handling | Stop backend temporarily; no fabricated success; show recovery and controlled retry policy |

## 5-minute presentation structure

Problem: shoppers abandon ecommerce when checkout is confusing and support needs manual replies. Solution: customer can shop and get support inside WhatsApp while NexaMart remains the source of truth. Differentiation: real actions, not a chatbot FAQ; consent-based notifications; explicit confirmation and idempotency; accountable delivery metrics. Demo: one actual test order plus order status alert. Commercial path: offer the connector to merchants with supported backend APIs, price only after validating cost and support load. Do not invent revenue or conversion numbers.

Record these measurable results in your FYP evidence: time from first message to order, number of turns, actual product/cart/order IDs (redact personal data), order count before and after duplicate confirmation, checkout total, observed delivery receipt, actual test count, failure-recovery behavior. Compare to manual checkout in a controlled exercise; report median from multiple runs instead of one cherry-picked result. Record live test date and environment. Current package contains no measured live conversion or ROI claim.
