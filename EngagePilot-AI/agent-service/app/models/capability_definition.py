from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    String,
    Text,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.connection_capability_policy import (
        ConnectionCapabilityPolicy,
    )
    from app.models.connector_capability import ConnectorCapability


class CapabilityDefinition(
    UUIDPrimaryKeyMixin,
    TimestampMixin,
    Base,
):
    """Describe a general capability available to the agent platform."""

    __tablename__ = "capability_definitions"

    __table_args__ = (
        CheckConstraint(
            "action_type IN ('read', 'write')",
            name="ck_capability_definitions_action_type",
        ),
        CheckConstraint(
            "risk_level IN ('low', 'medium', 'high', 'critical')",
            name="ck_capability_definitions_risk_level",
        ),
        CheckConstraint(
            "default_execution_mode IN "
            "('disabled', 'direct', "
            "'customer_confirmation', 'owner_approval')",
            name="ck_capability_definitions_execution_mode",
        ),
    )

    key: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
        unique=True,
        index=True,
    )

    name: Mapped[str] = mapped_column(
        String(160),
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    module_key: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        index=True,
    )

    action_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    risk_level: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    default_execution_mode: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
        default="disabled",
        server_default="disabled",
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=true(),
    )

    connector_capabilities: Mapped[
        list["ConnectorCapability"]
    ] = relationship(
        back_populates="capability_definition",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    connection_policies: Mapped[
        list["ConnectionCapabilityPolicy"]
    ] = relationship(
        back_populates="capability_definition",
        passive_deletes=True,
    )

    def __repr__(self) -> str:
        return (
            f"CapabilityDefinition("
            f"id={self.id!r}, "
            f"key={self.key!r}, "
            f"module_key={self.module_key!r}"
            f")"
        )