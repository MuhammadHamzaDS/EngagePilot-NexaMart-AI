from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import Boolean, String, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.connected_system import ConnectedSystem
    from app.models.organization_membership import (
        OrganizationMembership,
    )


class Organization(
    UUIDPrimaryKeyMixin,
    TimestampMixin,
    Base,
):
    """Represent an organization using EngagePilot."""

    __tablename__ = "organizations"

    name: Mapped[str] = mapped_column(
        String(160),
        nullable=False,
    )

    slug: Mapped[str] = mapped_column(
        String(160),
        nullable=False,
        unique=True,
        index=True,
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=true(),
    )

    connected_systems: Mapped[list["ConnectedSystem"]] = relationship(
        back_populates="organization",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    memberships: Mapped[
        list["OrganizationMembership"]
    ] = relationship(
        back_populates="organization",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    def __repr__(self) -> str:
        return (
            f"Organization("
            f"id={self.id!r}, "
            f"name={self.name!r}, "
            f"slug={self.slug!r}"
            f")"
        )
