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
    Integer,
    String,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.knowledge_chunk import KnowledgeChunk


class KnowledgeDocument(
    UUIDPrimaryKeyMixin,
    TimestampMixin,
    Base,
):
    """Represent one business knowledge document."""

    __tablename__ = "knowledge_documents"

    __table_args__ = (
        CheckConstraint(
            "source_type IN "
            "("
            "'manual_text', "
            "'faq', "
            "'uploaded_file', "
            "'connector_import', "
            "'url'"
            ")",
            name="ck_knowledge_documents_source_type",
        ),
        CheckConstraint(
            "status IN "
            "("
            "'pending', "
            "'processing', "
            "'ready', "
            "'failed', "
            "'archived'"
            ")",
            name="ck_knowledge_documents_status",
        ),
        CheckConstraint(
            "chunk_count >= 0",
            name="ck_knowledge_documents_chunk_count",
        ),
        CheckConstraint(
            "version >= 1",
            name="ck_knowledge_documents_version",
        ),
        Index(
            "ix_knowledge_documents_organization_status",
            "organization_id",
            "status",
        ),
        Index(
            "ix_knowledge_documents_connection_status",
            "connected_system_id",
            "status",
        ),
        Index(
            "ix_knowledge_documents_organization_source",
            "organization_id",
            "source_type",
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

    connected_system_id: Mapped[UUID | None] = mapped_column(
        ForeignKey(
            "connected_systems.id",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
    )

    title: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    source_type: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="pending",
        server_default=text("'pending'"),
    )

    content_type: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
        default="text/plain",
        server_default=text("'text/plain'"),
    )

    original_filename: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
    )

    source_uri: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    language_code: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="auto",
        server_default=text("'auto'"),
    )

    raw_text: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    checksum: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        index=True,
    )

    chunk_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default=text("0"),
    )

    version: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
        server_default=text("1"),
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )

    processing_error: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    document_metadata: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )

    processed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    chunks: Mapped[list["KnowledgeChunk"]] = relationship(
        back_populates="document",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="KnowledgeChunk.chunk_index",
    )

    def __repr__(self) -> str:
        return (
            f"KnowledgeDocument("
            f"id={self.id!r}, "
            f"title={self.title!r}, "
            f"source_type={self.source_type!r}, "
            f"status={self.status!r}"
            f")"
        )