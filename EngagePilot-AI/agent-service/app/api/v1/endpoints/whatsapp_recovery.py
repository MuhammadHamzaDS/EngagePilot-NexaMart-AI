import os
from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import CurrentUser
from app.api.dependencies.organization_access import (
    ORGANIZATION_MANAGE_ROLES,
    require_connection_roles,
)
from app.db.session import get_database_session
from app.models.whatsapp_inbound_message import WhatsAppInboundMessage


router = APIRouter(
    tags=["WhatsApp Recovery"],
)


@router.get(
    "/connections/{connection_id}/whatsapp/recovery",
    summary="View WhatsApp message recovery report",
)
async def get_whatsapp_recovery(
    connection_id: UUID,
    current_user: CurrentUser,
    stuck_after_minutes: int = Query(
        default=5,
        ge=1,
        le=1440,
    ),
    limit: int = Query(
        default=20,
        ge=1,
        le=100,
    ),
    session: AsyncSession = Depends(
        get_database_session,
    ),
):
    # Verify authenticated user has owner/admin access.
    await require_connection_roles(
        session,
        connection_id=connection_id,
        current_user=current_user,
        roles=ORGANIZATION_MANAGE_ROLES,
    )

    configured_connection = os.getenv(
        "NEXAMART_CONNECTION_ID", ""
    ).strip()

    configured_phone = os.getenv(
        "WHATSAPP_PHONE_NUMBER_ID", ""
    ).strip()

    if not configured_connection or not configured_phone:
        raise HTTPException(
            status_code=503,
            detail="WhatsApp recovery configuration missing",
        )

    if str(connection_id) != configured_connection:
        raise HTTPException(
            status_code=404,
            detail="WhatsApp recovery not configured for this connection",
        )

    cutoff = datetime.now(timezone.utc) - timedelta(
        minutes=stuck_after_minutes
    )

    phone_filter = (
        WhatsAppInboundMessage.phone_number_id
        == configured_phone
    )

    stuck_filter = (
        (WhatsAppInboundMessage.status == "processing")
        & (WhatsAppInboundMessage.created_at < cutoff)
    )

    failed_filter = (
        WhatsAppInboundMessage.status == "failed"
    )

    stuck_count = (
        await session.execute(
            select(func.count())
            .select_from(WhatsAppInboundMessage)
            .where(phone_filter, stuck_filter)
        )
    ).scalar_one()

    failed_count = (
        await session.execute(
            select(func.count())
            .select_from(WhatsAppInboundMessage)
            .where(phone_filter, failed_filter)
        )
    ).scalar_one()

    rows = (
        await session.execute(
            select(WhatsAppInboundMessage)
            .where(
                phone_filter,
                stuck_filter | failed_filter,
            )
            .order_by(
                WhatsAppInboundMessage.created_at.asc()
            )
            .limit(limit)
        )
    ).scalars().all()

    return {
        "connection_id": str(connection_id),
        "stuck_count": stuck_count,
        "failed_count": failed_count,
        "items": [
            {
                "message_id": item.message_id,
                "status": (
                    "stuck"
                    if item.status == "processing"
                    else item.status
                ),
                "attempts": item.attempts,
                "created_at": (
                    item.created_at.isoformat()
                    if item.created_at
                    else None
                ),
            }
            for item in rows
        ],
    }
