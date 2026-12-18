from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import (
    Boolean,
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
    from app.models.capability_definition import CapabilityDefinition
    from app.models.connector_definition import ConnectorDefinition


class ConnectorCapability(
    UUIDPrimaryKeyMixin,
    TimestampMixin,
    Base,
):
    """Map a connector implementation to a general capability."""

    __tablename__ = "connector_capabilities"

    __table_args__ = (
        UniqueConstraint(
            "connector_definition_id",
            "capability_definition_id",
            name="uq_connector_capabilities_connector_capability",
        ),
        UniqueConstraint(
            "connector_definition_id",
            "implementation_key",
            name="uq_connector_capabilities_implementation_key",
        ),
        Index(
            "ix_connector_capabilities_connector_active",
            "connector_definition_id",
            "is_active",
        ),
    )

    connector_definition_id: Mapped[UUID] = mapped_column(
        ForeignKey(
            "connector_definitions.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    capability_definition_id: Mapped[UUID] = mapped_column(
        ForeignKey(
            "capability_definitions.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    implementation_key: Mapped[str] = mapped_column(
        String(180),
        nullable=False,
    )

    configuration_schema: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=true(),
    )

    connector_definition: Mapped[
        "ConnectorDefinition"
    ] = relationship(
        back_populates="supported_capabilities",
    )

    capability_definition: Mapped[
        "CapabilityDefinition"
    ] = relationship(
        back_populates="connector_capabilities",
    )

    def __repr__(self) -> str:
        return (
            f"ConnectorCapability("
            f"id={self.id!r}, "
            f"implementation_key={self.implementation_key!r}"
            f")"
        )