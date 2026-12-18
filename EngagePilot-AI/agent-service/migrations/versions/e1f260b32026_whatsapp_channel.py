"""Enable WhatsApp channel with durable inbox and sender isolation.

Revision ID: e1f260b32026
Revises: 9d2f6e1a4b73
"""
import sqlalchemy as sa
from alembic import op

revision = "e1f260b32026"
down_revision = "9d2f6e1a4b73"
branch_labels = None
depends_on = None


def upgrade():
    op.drop_constraint("ck_conversations_channel", "conversations", type_="check")
    op.create_check_constraint("ck_conversations_channel", "conversations", "channel IN ('widget', 'dashboard', 'api', 'whatsapp')")
    op.create_table("whatsapp_inbound_messages",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("message_id", sa.String(255), nullable=False, unique=True),
        sa.Column("phone_number_id", sa.String(64), nullable=False),
        sa.Column("wa_id", sa.String(32), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("reply_text", sa.Text()),
        sa.Column("outbound_message_id", sa.String(255)),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error", sa.String(240)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("processed_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_wa_inbox_status", "whatsapp_inbound_messages", ["status", "created_at"])
    op.create_table("whatsapp_threads",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("connected_system_id", sa.Uuid(), sa.ForeignKey("connected_systems.id", ondelete="CASCADE"), nullable=False),
        sa.Column("phone_number_id", sa.String(64), nullable=False),
        sa.Column("wa_id", sa.String(32), nullable=False),
        sa.Column("customer_identity", sa.String(255), nullable=False, server_default="guest"),
        sa.Column("conversation_id", sa.Uuid(), sa.ForeignKey("conversations.id", ondelete="SET NULL")),
        sa.UniqueConstraint("connected_system_id", "phone_number_id", "wa_id", name="uq_wa_thread_sender"),
    )


def downgrade():
    op.drop_table("whatsapp_threads")
    op.drop_index("ix_wa_inbox_status", table_name="whatsapp_inbound_messages")
    op.drop_table("whatsapp_inbound_messages")
    op.drop_constraint("ck_conversations_channel", "conversations", type_="check")
    op.create_check_constraint("ck_conversations_channel", "conversations", "channel IN ('widget', 'dashboard', 'api')")
