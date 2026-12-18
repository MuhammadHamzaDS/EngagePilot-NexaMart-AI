from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.whatsapp_inbound_message import WhatsAppInboundMessage


async def get_whatsapp_recovery_report(
    session: AsyncSession,
    *,
    stuck_after_minutes: int = 5,
    limit: int = 20,
) -> dict:
    """Read-only report for stuck and failed WhatsApp messages."""

    if not 1 <= stuck_after_minutes <= 1440:
        raise ValueError("Invalid recovery threshold")

    if not 1 <= limit <= 100:
        raise ValueError("Invalid report limit")

    cutoff = datetime.now(timezone.utc) - timedelta(
        minutes=stuck_after_minutes
    )

    stuck_condition = (
        (WhatsAppInboundMessage.status == "processing")
        & (WhatsAppInboundMessage.created_at < cutoff)
    )

    failed_condition = (
        WhatsAppInboundMessage.status == "failed"
    )

    stuck_count = (
        await session.execute(
            select(func.count()).select_from(
                WhatsAppInboundMessage
            ).where(stuck_condition)
        )
    ).scalar_one()

    failed_count = (
        await session.execute(
            select(func.count()).select_from(
                WhatsAppInboundMessage
            ).where(failed_condition)
        )
    ).scalar_one()

    rows = (
        await session.execute(
            select(WhatsAppInboundMessage)
            .where(stuck_condition | failed_condition)
            .order_by(WhatsAppInboundMessage.created_at.asc())
            .limit(limit)
        )
    ).scalars().all()

    return {
        "stuck_count": stuck_count,
        "failed_count": failed_count,
        "items": [
            {
                "message_id": row.message_id,
                "status": (
                    "stuck"
                    if row.status == "processing"
                    else row.status
                ),
                "attempts": row.attempts,
                "created_at": (
                    row.created_at.isoformat()
                    if row.created_at
                    else None
                ),
            }
            for row in rows
        ],
    }
