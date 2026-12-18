
"""Recover Django ticket result reporting without resending WhatsApp."""

import logging
import time


def ensure_schema(inbox):
    """Create a separate durable sync tracking table."""
    with inbox.db() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS ticket_result_sync (
                notice_id TEXT PRIMARY KEY,
                local_status TEXT NOT NULL,
                provider_id TEXT NOT NULL DEFAULT '',
                synced_at REAL NOT NULL
            )
        """)


def sync_ticket_results(inbox, store, limit=10):
    """Report locally finalized ticket outcomes to Django.

    This function NEVER calls WhatsApp.
    """
    ensure_schema(inbox)

    with inbox.db() as db:
        rows = db.execute("""
            SELECT
                n.id,
                n.status,
                COALESCE(n.provider_id, '') AS provider_id
            FROM notices AS n
            LEFT JOIN ticket_result_sync AS s
                ON s.notice_id = n.id
            WHERE
                n.id LIKE 'ticket:%'
                AND n.status IN (
                    'sent',
                    'failed',
                    'delivery_uncertain'
                )
                AND (
                    s.notice_id IS NULL
                    OR s.local_status != n.status
                    OR s.provider_id != COALESCE(n.provider_id, '')
                )
            ORDER BY n.due, n.id
            LIMIT ?
        """, (limit,)).fetchall()

    synced = 0

    for row in rows:
        local_id = row["id"]
        event_id = local_id.split(":", 1)[1]
        local_status = row["status"]
        provider_id = row["provider_id"]

        if not event_id.isdecimal():
            continue

        if local_status == "sent":
            # Django requires a real provider message ID.
            if not provider_id:
                logging.warning(
                    "Ticket result missing provider ID; manual review required"
                )
                continue
            outcome = "sent"
            error_code = ""

        elif local_status == "failed":
            outcome = "failed"
            error_code = "retry_exhausted"

        else:
            outcome = "uncertain"
            error_code = "delivery_uncertain"

        try:
            response = store.ticket_notice_result(
                event_id,
                outcome,
                provider_message_id=provider_id,
                error_code=error_code,
            )
        except Exception:
            logging.warning(
                "Ticket result sync failed; will retry later"
            )
            continue

        expected_status = {
            "sent": "SENT",
            "failed": "FAILED",
            "uncertain": "QUEUED",
        }[outcome]

        if (
            not isinstance(response, dict)
            or response.get("accepted") is not True
            or response.get("status") != expected_status
        ):
            logging.warning(
                "Ticket result not confirmed by Django"
            )
            continue

        # Mark synchronized only if the local result
        # has not changed during the API request.
        with inbox.db() as db:
            current = db.execute(
                "SELECT status, COALESCE(provider_id, '') "
                "FROM notices WHERE id=?",
                (local_id,),
            ).fetchone()

            if (
                current is None
                or current[0] != local_status
                or current[1] != provider_id
            ):
                continue

            db.execute("""
                INSERT INTO ticket_result_sync
                    (notice_id, local_status, provider_id, synced_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(notice_id) DO UPDATE SET
                    local_status=excluded.local_status,
                    provider_id=excluded.provider_id,
                    synced_at=excluded.synced_at
            """, (
                local_id,
                local_status,
                provider_id,
                time.time(),
            ))

        synced += 1

    return synced
