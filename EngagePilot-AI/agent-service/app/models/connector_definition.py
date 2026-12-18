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
    from app.models.connected_system import ConnectedSystem
    from app.models.connector_capability import ConnectorCapability


class ConnectorDefinition(
    UUIDPrimaryKeyMixin,
    TimestampMixin,
    Base,
):
    """Describe a connector supported by EngagePilot."""

    __tablename__ = "connector_definitions"

    __table_args__ = (
        CheckConstraint(
            "connector_type IN "
            "('oauth', 'api', 'native', 'plugin')",
            name="ck_connector_definitions_type",
        ),
    )

    key: Mapped[str] = mapped_column(
        String(100),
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

    connector_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    version: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="1.0.0",
        server_default="1.0.0",
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=true(),
    )

    connected_systems: Mapped[
        list["ConnectedSystem"]
    ] = relationship(
        back_populates="connector_definition",
    )

    supported_capabilities: Mapped[
        list["ConnectorCapability"]
    ] = relationship(
        back_populates="connector_definition",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    def __repr__(self) -> str:
        return (
            f"ConnectorDefinition("
            f"id={self.id!r}, "
            f"key={self.key!r}, "
            f"name={self.name!r}, "
            f"connector_type={self.connector_type!r}"
            f")"
        )