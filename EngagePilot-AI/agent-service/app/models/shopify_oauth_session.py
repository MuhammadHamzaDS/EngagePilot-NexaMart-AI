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
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class ShopifyOAuthSession(
    UUIDPrimaryKeyMixin,
    TimestampMixin,
    Base,
):
    """Represent one short-lived Shopify authorization attempt."""

    __tablename__ = "shopify_oauth_sessions"

    __table_args__ = (
        CheckConstraint(
            "status IN "
            "('pending', 'processing', 'completed', "
            "'failed', 'expired')",
            name="ck_shopify_oauth_sessions_status",
        ),
        Index(
            "ix_shopify_oauth_sessions_org_shop_status",
            "organization_id",
            "shop_domain",
            "status",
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

    initiated_by_user_id: Mapped[UUID] = mapped_column(
        ForeignKey(
            "users.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    connection_id: Mapped[UUID | None] = mapped_column(
        ForeignKey(
            "connected_systems.id",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
    )

    state_hash: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        unique=True,
    )

    shop_domain: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        index=True,
    )

    requested_scopes: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="pending",
        server_default="pending",
    )

    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        index=True,
    )

    consumed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    error_message: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    def __repr__(self) -> str:
        return (
            "ShopifyOAuthSession("
            f"id={self.id!r}, "
            f"organization_id={self.organization_id!r}, "
            f"shop_domain={self.shop_domain!r}, "
            f"status={self.status!r}"
            ")"
        )
