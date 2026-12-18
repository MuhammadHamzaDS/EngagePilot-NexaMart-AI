# NexaMart WhatsApp AI Agent — MASTER TESTING LIST (V3)

**23 November 2026** · Active payment method: **Cash on Delivery only**. Urdu script, Roman Urdu and English are supported for covered intents; unknown phrasing may need Groq/clarification.

**Status convention:** PENDING = must test on live WhatsApp + real Django backend; PASS = actual observed result recorded; FAIL = failed with screenshot/log. Do not mark PASS based on mocked API tests.

| ID | Module | Customer phrase / action | Expected outcome | Live status |
|---|---|---|---|---|
| AUTH-01 | Account & email | signup | Start new WhatsApp signup | PENDING |
| AUTH-02 | Account & email | mera account bana do | Collect full name | PENDING |
| AUTH-03 | Account & email | مجھے اکاؤنٹ بناؤ | Urdu-script signup | PENDING |
| AUTH-04 | Account & email | register me | New signup | PENDING |
| AUTH-05 | Account & email | Ali Ahmed | Collect registration name only during signup | PENDING |
| AUTH-06 | Account & email | customer@example.com | Send email OTP via Django SMTP | PENDING |
| AUTH-07 | Account & email | 123456 | Verify valid email OTP only while pending | PENDING |
| AUTH-08 | Account & email | 000000 | Reject wrong OTP | PENDING |
| AUTH-09 | Account & email | expired OTP | Reject and restart | PENDING |
| AUTH-10 | Account & email | email already registered | Reject duplicate signup and offer LOGIN | PENDING |
| AUTH-11 | Account & email | login | Start existing website account email verification | PENDING |
| AUTH-12 | Account & email | mera account pehle se hai | Start LINK flow | PENDING |
| AUTH-13 | Account & email | correct email OTP during LOGIN | Link existing customer to signed Meta WhatsApp sender | PENDING |
| AUTH-14 | Account & email | password in chat after OTP | Do not process as password; require secure one-time web form | PENDING |
| AUTH-15 | Account & email | DONE after secure form | Confirm Django identity now linked | PENDING |
| AUTH-16 | Account & email | show cart after signup | Same Django customer cart as website | PENDING |
| AUTH-17 | Account & email | LINK <one-time website code> | Legacy website authenticated linking remains available | PENDING |
| AUTH-18 | Account & email | account linked from another number | Do not grant private data without verification | PENDING |
| AUTH-19 | Account & email | STOP during signup | Stop current signup session | PENDING |
| AUTH-20 | Account & email | signup with invalid email | Reject without creating user | PENDING |
| AUTH-21 | Account & email | request OTP repeatedly | Rate limit resend | PENDING |
| AUTH-22 | Account & email | reused password setup token | Reject duplicate/expired use | PENDING |
| AUTH-23 | Account & email | website login using new email/password | Same created Django account works | PENDING |
| SHOP-01 | Products | sare products dikhao | List live full catalog with pagination | PENDING |
| SHOP-02 | Products | next | Next catalog page | PENDING |
| SHOP-03 | Products | previous | Previous catalog page | PENDING |
| SHOP-04 | Products | page 2 | Navigate to catalog page 2 | PENDING |
| SHOP-05 | Products | details 1 | Display selected product detail and picture | PENDING |
| SHOP-06 | Products | is ki price kia hai | Current selected product price | PENDING |
| SHOP-07 | Products | search headphones | Search live Django products | PENDING |
| SHOP-08 | Products | mujhe black shoes chahiye | Product search with attributes as supported | PENDING |
| SHOP-09 | Products | headphones under 6000 | Search with max-price filter | PENDING |
| SHOP-10 | Products | is it in stock | Real inventory check | PENDING |
| SHOP-11 | Products | ye wala | Context-based selection or clarification | PENDING |
| SHOP-12 | Products | unknown product | No fabricated product details | PENDING |
| CART-01 | Cart | add JBL headphones | Add real in-stock product to verified customer cart | PENDING |
| CART-02 | Cart | add 2 JBL headphones | Add quantity two | PENDING |
| CART-03 | Cart | show cart | Return real shared cart | PENDING |
| CART-04 | Cart | quantity 1 3 | Set line item quantity to three | PENDING |
| CART-05 | Cart | remove 1 | Remove cart item | PENDING |
| CART-06 | Cart | clear cart | Request explicit confirmation before clearing | PENDING |
| CART-07 | Cart | confirm clear | Clear actual cart | PENDING |
| CART-08 | Cart | add to cart while unlinked | Request SIGNUP or LOGIN before private operation | PENDING |
| CART-09 | Cart | cart after WhatsApp relink | Verify customer has correct cart, no leakage | PENDING |
| COD-01 | Cash on Delivery only | checkout | Begin COD checkout | PENDING |
| COD-02 | Cash on Delivery only | new address | Guide required delivery fields | PENDING |
| COD-03 | Cash on Delivery only | save address | Save to Django after explicit confirmation | PENDING |
| COD-04 | Cash on Delivery only | select shipping 1 | Allow only COD-eligible shipping method | PENDING |
| COD-05 | Cash on Delivery only | COD | Cash on delivery accepted | PENDING |
| COD-06 | Cash on Delivery only | bank transfer | Refuse method and explain COD only | PENDING |
| COD-07 | Cash on Delivery only | Raast se payment karna hai | Refuse online payment | PENDING |
| COD-08 | Cash on Delivery only | JazzCash se pay karna hai | Refuse online payment | PENDING |
| COD-09 | Cash on Delivery only | confirm order <code> | Call idempotent Django checkout.place with CASH_ON_DELIVERY | PENDING |
| COD-10 | Cash on Delivery only | checkout without final confirmation | Do not place order | PENDING |
| COD-11 | Cash on Delivery only | COD unavailable for address | Stop; no bank fallback | PENDING |
| COD-12 | Cash on Delivery only | repeat confirm code | No duplicate order | PENDING |
| COD-13 | Cash on Delivery only | cart changed before confirm | Reject old quote and restart | PENDING |
| ORD-01 | Orders & delivery | my orders | Fetch verified customer orders | PENDING |
| ORD-02 | Orders & delivery | order status ORD-123 | Get owned order status | PENDING |
| ORD-03 | Orders & delivery | track ORD-123 | Shipment details from Django | PENDING |
| ORD-04 | Orders & delivery | cancel order ORD-123 | Ask for confirmation and validate cancellation eligibility | PENDING |
| ORD-05 | Orders & delivery | confirm cancel | Cancel permitted owned order | PENDING |
| ORD-06 | Orders & delivery | where is my parcel | Track or request order reference | PENDING |
| ORD-07 | Orders & delivery | someone else order reference | Reject unauthorized order access | PENDING |
| ORD-08 | Orders & delivery | delivery address change | Check change eligibility and verify customer | PENDING |
| CMP-01 | Complaints & tickets | my headphones are damaged | Start order-linked complaint | PENDING |
| CMP-02 | Complaints & tickets | mere headphones kharab hain | Understand Roman Urdu defect | PENDING |
| CMP-03 | Complaints & tickets | میری شکایت درج کرو | Understand Urdu-script complaint | PENDING |
| CMP-04 | Complaints & tickets | wrong item aya hai | Classify wrong product complaint | PENDING |
| CMP-05 | Complaints & tickets | parcel missing hai | Classify order/delivery issue | PENDING |
| CMP-06 | Complaints & tickets | order number 1 | Use only verified customer recent order | PENDING |
| CMP-07 | Complaints & tickets | GENERAL | Create general support request without order | PENDING |
| CMP-08 | Complaints & tickets | left earbud not working | Store customer issue description | PENDING |
| CMP-09 | Complaints & tickets | CONFIRM TICKET | Create Django persistent Ticket + TicketMessage | PENDING |
| CMP-10 | Complaints & tickets | without CONFIRM TICKET | Do not create ticket | PENDING |
| CMP-11 | Complaints & tickets | TICKET STATUS TKT-XXXX | Fetch owned ticket status only | PENDING |
| CMP-12 | Complaints & tickets | reply ticket TKT-XXXX | Add new persistent ticket message | PENDING |
| CMP-13 | Complaints & tickets | my tickets | List verified customer tickets | PENDING |
| CMP-14 | Complaints & tickets | another customer ticket id | Return 404 without private data | PENDING |
| CMP-15 | Complaints & tickets | same complaint multiple times | Warn/avoid duplicate; manual review if needed | PENDING |
| CMP-16 | Complaints & tickets | human support | Offer human takeover or ticket according to enabled feature | PENDING |
| CMP-17 | Complaints & tickets | photo of damaged item | Text-only in V3; media attachment is future work | PENDING |
| LANG-01 | Language understanding | Hello | Reply English greeting where supported | PENDING |
| LANG-02 | Language understanding | AoA | Natural Roman Urdu greeting | PENDING |
| LANG-03 | Language understanding | سلام | Urdu greeting | PENDING |
| LANG-04 | Language understanding | مجھے ہیڈفون دکھاؤ | Normalize Urdu-script product search | PENDING |
| LANG-05 | Language understanding | مجھے اکاؤنٹ بناؤ | Normalize Urdu-script signup | PENDING |
| LANG-06 | Language understanding | میری شکایت درج کرو | Normalize Urdu-script complaint | PENDING |
| LANG-07 | Language understanding | show me headphones | English product search | PENDING |
| LANG-08 | Language understanding | mujhe headphones dikhao | Roman Urdu search | PENDING |
| LANG-09 | Language understanding | bank transfer karna hai | Roman Urdu COD-only message | PENDING |
| LANG-10 | Language understanding | Raast payment | Online payment refused | PENDING |
| LANG-11 | Language understanding | ambiguous waala product | Ask clarifying product number | PENDING |
| LANG-12 | Language understanding | unrecognized mixed-language request | Conservative fallback; no fictitious action | PENDING |
| RAG-01 | Policies and support | return policy | Approved knowledge document or live policy | PENDING |
| RAG-02 | Policies and support | refund policy | Explain policy without promising automatic refund | PENDING |
| RAG-03 | Policies and support | delivery charges | Actual shipping rates/approved policy | PENDING |
| RAG-04 | Policies and support | manager se baat karwao | Support route; no fake live human availability | PENDING |
| RAG-05 | Policies and support | complaint closed but issue persists | Handle via eligible ticket reply/support | PENDING |

## Running the acceptance tests

1. Start PostgreSQL, Django 8001, WhatsApp agent 8002, worker, ngrok and Control Center 8003 (not the old monitor).
2. Test using only your Meta-authorized recipient and a dedicated test customer account/database.
3. For each case record date, WhatsApp message, backend API result and screenshot; set PASS/FAIL and note error.
4. For signup, verify real email received and website login succeeds; never paste real OTP/password into screenshots.
5. For COD, check the Django order payment method is exactly CASH_ON_DELIVERY and paid status is NOT marked paid.
6. For complaints, verify the Django Tickets table row and its linked Order/Customer and TicketMessage history.
7. When implementing new phrases, append new IDs. Do not renumber existing tests.

**Total test cases: 99**
