"""Link agent runs to capability executions.

Revision ID: 0a62984753ca
Revises: f222d32514c1
Create Date: 2026-08-04 14:54:33.520405
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# Revision identifiers used by Alembic.
revision: str = "0a62984753ca"

down_revision: Union[
    str,
    Sequence[str],
    None,
] = "f222d32514c1"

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


OLD_PROCESSING_STATUS_CONSTRAINT = (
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


NEW_PROCESSING_STATUS_CONSTRAINT = (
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
    ")"
)


CAPABILITY_EXECUTION_FOREIGN_KEY_NAME = (
    "fk_agent_runs_capability_execution_id_"
    "capability_executions"
)


def upgrade() -> None:
    """Link agent runs with capability executions."""

    # Remove the previous processing-status constraint before
    # introducing additional allowed states.
    op.drop_constraint(
        "ck_agent_runs_processing_status",
        "agent_runs",
        type_="check",
    )

    op.add_column(
        "agent_runs",
        sa.Column(
            "capability_execution_id",
            sa.Uuid(),
            nullable=True,
        ),
    )

    op.alter_column(
        "agent_runs",
        "processing_status",
        existing_type=sa.VARCHAR(length=40),
        type_=sa.String(length=50),
        existing_nullable=False,
        existing_server_default=sa.text(
            "'not_started'::character varying"
        ),
    )

    op.create_index(
        op.f("ix_agent_runs_capability_execution_id"),
        "agent_runs",
        ["capability_execution_id"],
        unique=False,
    )

    op.create_unique_constraint(
        "uq_agent_runs_capability_execution_id",
        "agent_runs",
        ["capability_execution_id"],
    )

    op.create_foreign_key(
        CAPABILITY_EXECUTION_FOREIGN_KEY_NAME,
        "agent_runs",
        "capability_executions",
        ["capability_execution_id"],
        ["id"],
        ondelete="SET NULL",
    )

    op.create_check_constraint(
        "ck_agent_runs_processing_status",
        "agent_runs",
        NEW_PROCESSING_STATUS_CONSTRAINT,
    )


def downgrade() -> None:
    """Remove the capability-execution link from agent runs."""

    op.drop_constraint(
        "ck_agent_runs_processing_status",
        "agent_runs",
        type_="check",
    )

    # Convert statuses that did not exist before this migration
    # into statuses supported by the previous schema.
    op.execute(
        sa.text(
            """
            UPDATE agent_runs
            SET processing_status = CASE
                WHEN processing_status IN (
                    'awaiting_customer_confirmation',
                    'awaiting_owner_approval'
                )
                THEN 'awaiting_tool'

                WHEN processing_status = 'blocked'
                THEN 'failed'

                ELSE processing_status
            END
            WHERE processing_status IN (
                'awaiting_customer_confirmation',
                'awaiting_owner_approval',
                'blocked'
            )
            """
        )
    )

    op.drop_constraint(
        CAPABILITY_EXECUTION_FOREIGN_KEY_NAME,
        "agent_runs",
        type_="foreignkey",
    )

    op.drop_constraint(
        "uq_agent_runs_capability_execution_id",
        "agent_runs",
        type_="unique",
    )

    op.drop_index(
        op.f("ix_agent_runs_capability_execution_id"),
        table_name="agent_runs",
    )

    op.alter_column(
        "agent_runs",
        "processing_status",
        existing_type=sa.String(length=50),
        type_=sa.VARCHAR(length=40),
        existing_nullable=False,
        existing_server_default=sa.text(
            "'not_started'::character varying"
        ),
    )

    op.create_check_constraint(
        "ck_agent_runs_processing_status",
        "agent_runs",
        OLD_PROCESSING_STATUS_CONSTRAINT,
    )

    op.drop_column(
        "agent_runs",
        "capability_execution_id",
    )