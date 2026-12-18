from datetime import datetime, timezone

from sqlalchemy import update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.whatsapp_inbound_message import WhatsAppInboundMessage


class WhatsAppInboxRepository:
    """Safely claim and track WhatsApp webhook messages."""

    async def claim_message(
        self,
        session: AsyncSession,
        *,
        message_id: str,
        phone_number_id: str,
        wa_id: str,
        content: str,
    ) -> bool:
        """Return True only for the first successful claim."""

        if not message_id or len(message_id) > 255:
            raise ValueError("Invalid WhatsApp message ID")

        if not phone_number_id or len(phone_number_id) > 64:
            raise ValueError("Invalid phone number ID")

        if not wa_id or len(wa_id) > 32:
            raise ValueError("Invalid WhatsApp sender ID")

        statement = (
            insert(WhatsAppInboundMessage)
            .values(
                message_id=message_id,
                phone_number_id=phone_number_id,
                wa_id=wa_id,
                content=content,
                status="processing",
                attempts=1,
            )
            .on_conflict_do_nothing(
                index_elements=["message_id"],
            )
            .returning(WhatsAppInboundMessage.id)
        )

        result = await session.execute(statement)
        claimed = result.scalar_one_or_none() is not None

        await session.commit()

        return claimed

    async def mark_succeeded(
        self,
        session: AsyncSession,
        *,
        message_id: str,
        outbound_message_id: str | None = None,
    ) -> None:
        statement = (
            update(WhatsAppInboundMessage)
            .where(
                WhatsAppInboundMessage.message_id == message_id,
                WhatsAppInboundMessage.status == "processing",
            )
            .values(
                status="succeeded",
                outbound_message_id=outbound_message_id,
                error=None,
                processed_at=datetime.now(timezone.utc),
            )
        )

        await session.execute(statement)
        await session.commit()

    async def mark_failed(
        self,
        session: AsyncSession,
        *,
        message_id: str,
    ) -> None:
        statement = (
            update(WhatsAppInboundMessage)
            .where(
                WhatsAppInboundMessage.message_id == message_id,
                WhatsAppInboundMessage.status == "processing",
            )
            .values(
                status="failed",
                error="Registration Flow processing failed",
                processed_at=datetime.now(timezone.utc),
            )
        )

        await session.execute(statement)
        await session.commit()


whatsapp_inbox_repository = WhatsAppInboxRepository()
