from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class AgentRun(
    UUIDPrimaryKeyMixin,
    TimestampMixin,
    Base,
):
    """Represent one agent run for a conversation message."""

    __tablename__ = "agent_runs"

    __table_args__ = (
        CheckConstraint(
            "status IN ('routing', 'routed', 'failed')",
            name="ck_agent_runs_status",
        ),
        CheckConstraint(
            "route IS NULL OR route IN "
            "('general', 'tool', 'rag', "
            "'rag_and_tool', 'clarification')",
            name="ck_agent_runs_route",
        ),
        CheckConstraint(
            "workflow_status IS NULL OR workflow_status IN "
            "("
            "'general_response_required', "
            "'tool_execution_required', "
            "'rag_retrieval_required', "
            "'rag_and_tool_required', "
            "'clarification_required'"
            ")",
            name="ck_agent_runs_workflow_status",
        ),
        CheckConstraint(
            "processing_status IN "
            "("
            "'not_started', "
            "'processing', "
            "'awaiting_tool', "
            "'awaiting_customer_confirmation', "
            "'awaiting_owner_approval', "
            "'awaiting_rag', "
            "'awaiting_rag_and_tool', "
            "'blocked', "
            "'completed', "
            "'failed'"
            ")",
            name="ck_agent_runs_processing_status",
        ),
        UniqueConstraint(
            "source_message_id",
            name="uq_agent_runs_source_message_id",
        ),
        UniqueConstraint(
            "response_message_id",
            name="uq_agent_runs_response_message_id",
        ),
        UniqueConstraint(
            "capability_execution_id",
            name="uq_agent_runs_capability_execution_id",
        ),
        Index(
            "ix_agent_runs_conversation_created",
            "conversation_id",
            "created_at",
        ),
        Index(
            "ix_agent_runs_organization_status",
            "organization_id",
            "status",
        ),
        Index(
            "ix_agent_runs_processing_status",
            "processing_status",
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

    conversation_id: Mapped[UUID] = mapped_column(
        ForeignKey(
            "conversations.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    source_message_id: Mapped[UUID] = mapped_column(
        ForeignKey(
            "conversation_messages.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    response_message_id: Mapped[UUID | None] = mapped_column(
        ForeignKey(
            "conversation_messages.id",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
    )

    capability_execution_id: Mapped[UUID | None] = mapped_column(
        ForeignKey(
            "capability_executions.id",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
    )

    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="routing",
        server_default=text("'routing'"),
    )

    processing_status: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="not_started",
        server_default=text("'not_started'"),
    )

    route: Mapped[str | None] = mapped_column(
        String(40),
        nullable=True,
    )

    workflow_status: Mapped[str | None] = mapped_column(
        String(60),
        nullable=True,
    )

    capability_key: Mapped[str | None] = mapped_column(
        String(150),
        nullable=True,
        index=True,
    )

    arguments: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )

    normalized_user_request: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    detected_language: Mapped[str | None] = mapped_column(
        String(30),
        nullable=True,
    )

    response_language: Mapped[str | None] = mapped_column(
        String(30),
        nullable=True,
    )

    clarification_question: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    confidence: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    decision_note: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    error_message: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    processing_error_message: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    run_metadata: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )

    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    processing_started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    processed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    def __repr__(self) -> str:
        return (
            f"AgentRun("
            f"id={self.id!r}, "
            f"status={self.status!r}, "
            f"processing_status={self.processing_status!r}, "
            f"route={self.route!r}, "
            f"capability_execution_id="
            f"{self.capability_execution_id!r}"
            f")"
        )