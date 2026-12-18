from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    false,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.capability_definition import CapabilityDefinition
    from app.models.connected_system import ConnectedSystem


class ConnectionCapabilityPolicy(
    UUIDPrimaryKeyMixin,
    TimestampMixin,
    Base,
):
    """Store capability permissions for one connected system."""

    __tablename__ = "connection_capability_policies"

    __table_args__ = (
        CheckConstraint(
            "execution_mode IN "
            "('disabled', 'direct', "
            "'customer_confirmation', 'owner_approval')",
            name="ck_connection_capability_policies_execution_mode",
        ),
        UniqueConstraint(
            "connected_system_id",
            "capability_definition_id",
            name="uq_connection_capability_policies_connection_capability",
        ),
        Index(
            "ix_connection_capability_policies_connection_enabled",
            "connected_system_id",
            "is_enabled",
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

    capability_definition_id: Mapped[UUID] = mapped_column(
        ForeignKey(
            "capability_definitions.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
        index=True,
    )

    is_enabled: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=false(),
    )

    execution_mode: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
        default="disabled",
        server_default="disabled",
    )

    settings: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )

    connected_system: Mapped[
        "ConnectedSystem"
    ] = relationship(
        back_populates="capability_policies",
    )

    capability_definition: Mapped[
        "CapabilityDefinition"
    ] = relationship(
        back_populates="connection_policies",
    )

    def __repr__(self) -> str:
        return (
            f"ConnectionCapabilityPolicy("
            f"id={self.id!r}, "
            f"is_enabled={self.is_enabled!r}, "
            f"execution_mode={self.execution_mode!r}"
            f")"
        )