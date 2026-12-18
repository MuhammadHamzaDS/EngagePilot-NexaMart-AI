from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    String,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.conversation import Conversation


class ConversationMessage(
    UUIDPrimaryKeyMixin,
    TimestampMixin,
    Base,
):
    """Represent one message inside a conversation."""

    __tablename__ = "conversation_messages"

    __table_args__ = (
        CheckConstraint(
            "sender_type IN "
            "('customer', 'assistant', 'owner', 'system', 'tool')",
            name="ck_conversation_messages_sender_type",
        ),
        CheckConstraint(
            "message_type IN "
            "("
            "'text', "
            "'action_request', "
            "'action_result', "
            "'confirmation_request', "
            "'approval_request', "
            "'error'"
            ")",
            name="ck_conversation_messages_type",
        ),
        CheckConstraint(
            "char_length(trim(content)) > 0",
            name="ck_conversation_messages_content_not_empty",
        ),
        Index(
            "ix_conversation_messages_conversation_created",
            "conversation_id",
            "created_at",
        ),
    )

    conversation_id: Mapped[UUID] = mapped_column(
        ForeignKey(
            "conversations.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    sender_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    message_type: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
        default="text",
        server_default=text("'text'"),
    )

    content: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    language_code: Mapped[str | None] = mapped_column(
        String(30),
        nullable=True,
    )

    normalized_text: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    message_metadata: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )

    conversation: Mapped["Conversation"] = relationship(
        back_populates="messages",
    )

    def __repr__(self) -> str:
        return (
            f"ConversationMessage("
            f"id={self.id!r}, "
            f"sender_type={self.sender_type!r}, "
            f"message_type={self.message_type!r}, "
            f"conversation_id={self.conversation_id!r}"
            f")"
        )