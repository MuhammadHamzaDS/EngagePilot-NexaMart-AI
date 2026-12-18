from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.conversation_message import ConversationMessage


class Conversation(
    UUIDPrimaryKeyMixin,
    TimestampMixin,
    Base,
):
    """Represent a customer or owner conversation."""

    __tablename__ = "conversations"

    __table_args__ = (
        CheckConstraint(
            "channel IN ('widget', 'dashboard', 'api')",
            name="ck_conversations_channel",
        ),
        CheckConstraint(
            "status IN ('active', 'closed', 'archived')",
            name="ck_conversations_status",
        ),
        Index(
            "ix_conversations_organization_status",
            "organization_id",
            "status",
        ),
        Index(
            "ix_conversations_connection_customer",
            "connected_system_id",
            "external_customer_id",
        ),
        Index(
            "ix_conversations_last_message_at",
            "last_message_at",
        ),
    )

    organization_id: Mapped[UUID] = mapped_column(
        ForeignKey(
            "organizations.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    connected_system_id: Mapped[UUID] = mapped_column(
        ForeignKey(
            "connected_systems.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    external_customer_id: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        index=True,
    )

    title: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    channel: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="widget",
        server_default=text("'widget'"),
    )

    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="active",
        server_default=text("'active'"),
    )

    preferred_language: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="auto",
        server_default=text("'auto'"),
    )

    conversation_metadata: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )

    last_message_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    messages: Mapped[list["ConversationMessage"]] = relationship(
        back_populates="conversation",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="ConversationMessage.created_at",
    )

    def __repr__(self) -> str:
        return (
            f"Conversation("
            f"id={self.id!r}, "
            f"status={self.status!r}, "
            f"channel={self.channel!r}, "
            f"connected_system_id={self.connected_system_id!r}"
            f")"
        )