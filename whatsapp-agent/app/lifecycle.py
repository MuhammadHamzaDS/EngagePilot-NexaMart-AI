import httpx
from .store import StoreError

def poll(inbox,store):
    ids=[str(x) for x in store.lifecycle_pending()[:5]]
    inbox.put_notices(ids)  # commit before acknowledging any server event
    for i in ids:store.lifecycle_ack(i)

def retryable(exc):
    # Explicit rejection or failure to connect: safe retry. Read/write timeout or 5xx may be accepted upstream.
    return isinstance(exc,httpx.ConnectError) or isinstance(exc,httpx.ConnectTimeout) or (isinstance(exc,httpx.HTTPStatusError) and exc.response.status_code==429)

def deliver(inbox,store,wa,config):
    # NEXAMART_ORDER_NOTICE_FILTER
    row=inbox.claim_notice(kind="order")
    if not row:return False
    i=row['id']
    try:event=store.lifecycle_event(i)
    except StoreError as e:
        inbox.notice_result(i,'suppressed' if e.status in (404,410) else 'retry');return True
    if not event.get('eligible'):
        inbox.notice_result(i,'suppressed');return True
    try:
        provider=wa.send_template(event['to'],config.lifecycle_template,config.lifecycle_language,event['order_number'],event['update'])
        inbox.notice_result(i,'sent',provider)
    except Exception as e:inbox.notice_result(i,'retry' if retryable(e) else 'delivery_uncertain')
    return True


# NEXAMART_TICKET_NOTICE_POLL
def poll_ticket_notices(inbox, store):
    """Persist complaint events locally before acknowledging Django."""
    ids = [
        str(x)
        for x in store.ticket_notice_pending()[:5]
    ]

    for event_id in ids:
        if not event_id.isdecimal():
            continue

        # Namespaced IDs prevent collisions with order notifications.
        local_id = "ticket:" + event_id

        # Existing Inbox uses SQLite INSERT OR IGNORE.
        # The event is committed before Django acknowledgement.
        inbox.put_notices([local_id])

        store.ticket_notice_ack(event_id)

    return len(ids)


# NEXAMART_TICKET_NOTICE_DELIVERY
def deliver_ticket_notice(inbox, store, wa, template):
    """Send a queued complaint update and report the outcome."""

    # NEXAMART_TICKET_RESULT_REPORTING_V1
    if not template:
        return False

    row = inbox.claim_notice(kind="ticket")
    if not row:
        return False

    local_id = str(row["id"])

    if not local_id.startswith("ticket:"):
        inbox.notice_result(local_id, "delivery_uncertain")
        return True

    event_id = local_id.split(":", 1)[1]

    try:
        event = store.ticket_notice_event(event_id)
    except StoreError as exc:
        inbox.notice_result(
            local_id,
            "suppressed" if exc.status in (404, 410)
            else "retry",
        )
        return True
    except Exception:
        inbox.notice_result(local_id, "retry")
        return True

    if not event.get("eligible"):
        inbox.notice_result(local_id, "suppressed")
        return True

    # Sending and result reporting must use separate try blocks.
    # Otherwise a Django reporting failure could cause a resend.
    try:
        provider_id = wa.send_template(
            event["to"],
            template,
            "en_US",
            event["ticket_number"],
            event["update"],
        )
    except Exception as exc:
        outcome = (
            "retry" if retryable(exc)
            else "delivery_uncertain"
        )

        inbox.notice_result(local_id, outcome)

        if outcome == "delivery_uncertain":
            try:
                store.ticket_notice_result(
                    event_id,
                    "uncertain",
                    error_code="delivery_uncertain",
                )
            except Exception:
                import logging
                logging.warning(
                    "Complaint delivery uncertainty could not "
                    "be reported to Django"
                )

        return True

    # Meta accepted the request.
    # Save its message ID locally BEFORE calling Django.
    inbox.notice_result(
        local_id,
        "sent",
        provider_id,
    )

    # If this API call fails, do NOT resend the message.
    try:
        store.ticket_notice_result(
            event_id,
            "sent",
            provider_message_id=provider_id,
        )
    except Exception:
        import logging
        logging.warning(
            "Complaint accepted by Meta, but Django result "
            "synchronization failed; reconciliation required"
        )

    return True
