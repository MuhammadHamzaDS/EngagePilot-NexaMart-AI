from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
    text,
    true,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.connected_system import ConnectedSystem


class ConnectionCredential(
    UUIDPrimaryKeyMixin,
    TimestampMixin,
    Base,
):
    """Store encrypted credentials for a connected system."""

    __tablename__ = "connection_credentials"

    __table_args__ = (
        CheckConstraint(
            "credential_type IN "
            "('api_token', 'oauth2', 'basic_auth', 'custom')",
            name="ck_connection_credentials_type",
        ),
        UniqueConstraint(
            "connected_system_id",
            name="uq_connection_credentials_connected_system",
        ),
    )

    connected_system_id: Mapped[UUID] = mapped_column(
        ForeignKey(
            "connected_systems.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    credential_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    encrypted_payload: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    credential_keys: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
        server_default=text("'[]'::jsonb"),
    )

    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    last_rotated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP"),
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=true(),
    )

    connected_system: Mapped["ConnectedSystem"] = relationship(
        back_populates="credential",
    )

    def __repr__(self) -> str:
        return (
            f"ConnectionCredential("
            f"id={self.id!r}, "
            f"connected_system_id={self.connected_system_id!r}, "
            f"credential_type={self.credential_type!r}, "
            f"is_active={self.is_active!r}"
            f")"
        )