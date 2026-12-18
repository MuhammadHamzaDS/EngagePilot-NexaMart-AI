from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    text,
    true,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.connection_capability_policy import (
        ConnectionCapabilityPolicy,
    )
    from app.models.connection_credential import ConnectionCredential
    from app.models.connector_definition import ConnectorDefinition
    from app.models.organization import Organization


class ConnectedSystem(
    UUIDPrimaryKeyMixin,
    TimestampMixin,
    Base,
):
    """Represent an external system connected to an organization."""

    __tablename__ = "connected_systems"

    __table_args__ = (
        CheckConstraint(
            "status IN "
            "('pending', 'connected', 'error', 'disabled')",
            name="ck_connected_systems_status",
        ),
        UniqueConstraint(
            "organization_id",
            "name",
            name="uq_connected_systems_organization_name",
        ),
        Index(
            "ix_connected_systems_organization_status",
            "organization_id",
            "status",
        ),
        Index(
            "uq_connected_systems_connector_external_identifier",
            "connector_definition_id",
            "external_identifier",
            unique=True,
            postgresql_where=text(
                "external_identifier IS NOT NULL"
            ),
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

    connector_definition_id: Mapped[UUID] = mapped_column(
        ForeignKey(
            "connector_definitions.id",
            ondelete="RESTRICT",
        ),
        nullable=False,
        index=True,
    )

    name: Mapped[str] = mapped_column(
        String(160),
        nullable=False,
    )

    external_identifier: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        index=True,
    )

    base_url: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="pending",
        server_default="pending",
    )

    settings: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )

    last_synced_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=true(),
    )

    organization: Mapped["Organization"] = relationship(
        back_populates="connected_systems",
    )

    connector_definition: Mapped[
        "ConnectorDefinition"
    ] = relationship(
        back_populates="connected_systems",
    )

    capability_policies: Mapped[
        list["ConnectionCapabilityPolicy"]
    ] = relationship(
        back_populates="connected_system",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    credential: Mapped[
        "ConnectionCredential | None"
    ] = relationship(
        back_populates="connected_system",
        cascade="all, delete-orphan",
        passive_deletes=True,
        uselist=False,
    )

    def __repr__(self) -> str:
        return (
            f"ConnectedSystem("
            f"id={self.id!r}, "
            f"name={self.name!r}, "
            f"status={self.status!r}, "
            f"organization_id={self.organization_id!r}"
            f")"
        )

