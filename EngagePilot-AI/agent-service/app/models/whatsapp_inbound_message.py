from __future__ import annotations

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class WhatsAppInboundMessage(Base):
    """Track incoming WhatsApp messages and processing attempts."""

    __tablename__ = "whatsapp_inbound_messages"

    id: Mapped[UUID] = mapped_column(
        primary_key=True,
        default=uuid4,
    )

    message_id: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        unique=True,
    )

    phone_number_id: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    wa_id: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
    )

    content: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="pending",
        server_default="pending",
    )

    reply_text: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    outbound_message_id: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    attempts: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
    )

    error: Mapped[str | None] = mapped_column(
        String(240),
        nullable=True,
    )

    created_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )

    processed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
