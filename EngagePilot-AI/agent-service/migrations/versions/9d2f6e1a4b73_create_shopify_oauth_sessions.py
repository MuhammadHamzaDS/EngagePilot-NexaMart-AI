"""Create secure Shopify OAuth sessions.

Revision ID: 9d2f6e1a4b73
Revises: 6c5b0e91a2f4
Create Date: 2026-08-06 09:30:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


revision: str = "9d2f6e1a4b73"
down_revision: str | None = "6c5b0e91a2f4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create one-time OAuth state storage and unique shop identity."""

    op.create_index(
        "uq_connected_systems_connector_external_identifier",
        "connected_systems",
        [
            "connector_definition_id",
            "external_identifier",
        ],
        unique=True,
        postgresql_where=sa.text(
            "external_identifier IS NOT NULL"
        ),
    )

    op.create_table(
        "shopify_oauth_sessions",
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "initiated_by_user_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "connection_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
        sa.Column(
            "state_hash",
            sa.String(length=64),
            nullable=False,
        ),
        sa.Column(
            "shop_domain",
            sa.String(length=255),
            nullable=False,
        ),
        sa.Column(
            "requested_scopes",
            sa.Text(),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.String(length=30),
            server_default="pending",
            nullable=False,
        ),
        sa.Column(
            "expires_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column(
            "consumed_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "completed_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column(
            "error_message",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN "
            "('pending', 'processing', 'completed', "
            "'failed', 'expired')",
            name="ck_shopify_oauth_sessions_status",
        ),
        sa.ForeignKeyConstraint(
            ["connection_id"],
            ["connected_systems.id"],
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["initiated_by_user_id"],
            ["users.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("state_hash"),
    )

    op.create_index(
        op.f(
            "ix_shopify_oauth_sessions_organization_id"
        ),
        "shopify_oauth_sessions",
        ["organization_id"],
        unique=False,
    )
    op.create_index(
        op.f(
            "ix_shopify_oauth_sessions_initiated_by_user_id"
        ),
        "shopify_oauth_sessions",
        ["initiated_by_user_id"],
        unique=False,
    )
    op.create_index(
        op.f(
            "ix_shopify_oauth_sessions_connection_id"
        ),
        "shopify_oauth_sessions",
        ["connection_id"],
        unique=False,
    )
    op.create_index(
        op.f(
            "ix_shopify_oauth_sessions_shop_domain"
        ),
        "shopify_oauth_sessions",
        ["shop_domain"],
        unique=False,
    )
    op.create_index(
        op.f(
            "ix_shopify_oauth_sessions_expires_at"
        ),
        "shopify_oauth_sessions",
        ["expires_at"],
        unique=False,
    )
    op.create_index(
        "ix_shopify_oauth_sessions_org_shop_status",
        "shopify_oauth_sessions",
        [
            "organization_id",
            "shop_domain",
            "status",
        ],
        unique=False,
    )


def downgrade() -> None:
    """Remove Shopify OAuth state storage and shop uniqueness."""

    op.drop_index(
        "ix_shopify_oauth_sessions_org_shop_status",
        table_name="shopify_oauth_sessions",
    )
    op.drop_index(
        op.f(
            "ix_shopify_oauth_sessions_expires_at"
        ),
        table_name="shopify_oauth_sessions",
    )
    op.drop_index(
        op.f(
            "ix_shopify_oauth_sessions_shop_domain"
        ),
        table_name="shopify_oauth_sessions",
    )
    op.drop_index(
        op.f(
            "ix_shopify_oauth_sessions_connection_id"
        ),
        table_name="shopify_oauth_sessions",
    )
    op.drop_index(
        op.f(
            "ix_shopify_oauth_sessions_initiated_by_user_id"
        ),
        table_name="shopify_oauth_sessions",
    )
    op.drop_index(
        op.f(
            "ix_shopify_oauth_sessions_organization_id"
        ),
        table_name="shopify_oauth_sessions",
    )
    op.drop_table("shopify_oauth_sessions")

    op.drop_index(
        "uq_connected_systems_connector_external_identifier",
        table_name="connected_systems",
    )
