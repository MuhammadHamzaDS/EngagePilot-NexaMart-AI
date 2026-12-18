"""Add agent run processing fields.

Revision ID: f222d32514c1
Revises: 1a8100314bb2
Create Date: 2026-08-04 14:21:25.690130
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# Revision identifiers used by Alembic.
revision: str = "f222d32514c1"

down_revision: Union[
    str,
    Sequence[str],
    None,
] = "1a8100314bb2"

branch_labels: Union[
    str,
    Sequence[str],
    None,
] = None

depends_on: Union[
    str,
    Sequence[str],
    None,
] = None


PROCESSING_STATUS_CONSTRAINT = (
    "processing_status IN "
    "("
    "'not_started', "
    "'processing', "
    "'awaiting_tool', "
    "'awaiting_rag', "
    "'awaiting_rag_and_tool', "
    "'completed', "
    "'failed'"
    ")"
)


def upgrade() -> None:
    """Add agent-run response-processing fields."""

    op.add_column(
        "agent_runs",
        sa.Column(
            "response_message_id",
            sa.Uuid(),
            nullable=True,
        ),
    )

    op.add_column(
        "agent_runs",
        sa.Column(
            "processing_status",
            sa.String(length=40),
            server_default=sa.text("'not_started'"),
            nullable=False,
        ),
    )

    op.add_column(
        "agent_runs",
        sa.Column(
            "processing_error_message",
            sa.Text(),
            nullable=True,
        ),
    )

    op.add_column(
        "agent_runs",
        sa.Column(
            "processing_started_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )

    op.add_column(
        "agent_runs",
        sa.Column(
            "processed_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )

    # Existing source-message uniqueness is enforced through the
    # named uq_agent_runs_source_message_id unique constraint.
    # Therefore, its lookup index can be non-unique.
    op.drop_index(
        op.f("ix_agent_runs_source_message_id"),
        table_name="agent_runs",
    )

    op.create_index(
        op.f("ix_agent_runs_source_message_id"),
        "agent_runs",
        ["source_message_id"],
        unique=False,
    )

    op.create_index(
        "ix_agent_runs_processing_status",
        "agent_runs",
        ["processing_status"],
        unique=False,
    )

    op.create_index(
        op.f("ix_agent_runs_response_message_id"),
        "agent_runs",
        ["response_message_id"],
        unique=False,
    )

    op.create_unique_constraint(
        "uq_agent_runs_response_message_id",
        "agent_runs",
        ["response_message_id"],
    )

    op.create_foreign_key(
        "fk_agent_runs_response_message_id_conversation_messages",
        "agent_runs",
        "conversation_messages",
        ["response_message_id"],
        ["id"],
        ondelete="SET NULL",
    )

    op.create_check_constraint(
        "ck_agent_runs_processing_status",
        "agent_runs",
        PROCESSING_STATUS_CONSTRAINT,
    )


def downgrade() -> None:
    """Remove agent-run response-processing fields."""

    op.drop_constraint(
        "ck_agent_runs_processing_status",
        "agent_runs",
        type_="check",
    )

    op.drop_constraint(
        "fk_agent_runs_response_message_id_conversation_messages",
        "agent_runs",
        type_="foreignkey",
    )

    op.drop_constraint(
        "uq_agent_runs_response_message_id",
        "agent_runs",
        type_="unique",
    )

    op.drop_index(
        op.f("ix_agent_runs_response_message_id"),
        table_name="agent_runs",
    )

    op.drop_index(
        "ix_agent_runs_processing_status",
        table_name="agent_runs",
    )

    op.drop_index(
        op.f("ix_agent_runs_source_message_id"),
        table_name="agent_runs",
    )

    op.create_index(
        op.f("ix_agent_runs_source_message_id"),
        "agent_runs",
        ["source_message_id"],
        unique=True,
    )

    op.drop_column(
        "agent_runs",
        "processed_at",
    )

    op.drop_column(
        "agent_runs",
        "processing_started_at",
    )

    op.drop_column(
        "agent_runs",
        "processing_error_message",
    )

    op.drop_column(
        "agent_runs",
        "processing_status",
    )

    op.drop_column(
        "agent_runs",
        "response_message_id",
    )