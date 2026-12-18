from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class CapabilityExecution(
    UUIDPrimaryKeyMixin,
    TimestampMixin,
    Base,
):
    """Represent one requested capability execution."""

    __tablename__ = "capability_executions"

    __table_args__ = (
        CheckConstraint(
            "requested_by_type IN "
            "('customer', 'owner', 'agent', 'system')",
            name="ck_capability_executions_requested_by_type",
        ),
        CheckConstraint(
            "status IN "
            "("
            "'blocked', "
            "'ready', "
            "'awaiting_customer_confirmation', "
            "'awaiting_owner_approval', "
            "'executing', "
            "'succeeded', "
            "'failed', "
            "'cancelled'"
            ")",
            name="ck_capability_executions_status",
        ),
        CheckConstraint(
            "access_decision IN "
            "("
            "'execute_directly', "
            "'customer_confirmation_required', "
            "'owner_approval_required', "
            "'blocked'"
            ")",
            name="ck_capability_executions_access_decision",
        ),
        CheckConstraint(
            "execution_mode IN "
            "("
            "'disabled', "
            "'direct', "
            "'customer_confirmation', "
            "'owner_approval'"
            ")",
            name="ck_capability_executions_execution_mode",
        ),
        UniqueConstraint(
            "connected_system_id",
            "idempotency_key",
            name=(
                "uq_capability_executions_connection_"
                "idempotency_key"
            ),
        ),
        Index(
            "ix_capability_executions_connection_status",
            "connected_system_id",
            "status",
        ),
        Index(
            "ix_capability_executions_organization_created",
            "organization_id",
            "created_at",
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

    capability_definition_id: Mapped[UUID] = mapped_column(
        ForeignKey(
            "capability_definitions.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
        index=True,
    )

    requested_by_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    requested_by_id: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="blocked",
        server_default=text("'blocked'"),
    )

    access_decision: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    execution_mode: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
    )

    access_reason: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    input_payload: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )

    output_payload: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
    )

    error_message: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    idempotency_key: Mapped[str | None] = mapped_column(
        String(160),
        nullable=True,
    )

    confirmed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    approved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    def __repr__(self) -> str:
        return (
            f"CapabilityExecution("
            f"id={self.id!r}, "
            f"status={self.status!r}, "
            f"access_decision={self.access_decision!r}, "
            f"connected_system_id={self.connected_system_id!r}"
            f")"
        )