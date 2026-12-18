from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID

from pgvector.sqlalchemy import VECTOR
from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.mixins import TimestampMixin, UUIDPrimaryKeyMixin
from app.rag.constants import (
    KNOWLEDGE_EMBEDDING_DIMENSION,
)

if TYPE_CHECKING:
    from app.models.knowledge_document import KnowledgeDocument


class KnowledgeChunk(
    UUIDPrimaryKeyMixin,
    TimestampMixin,
    Base,
):
    """Represent one searchable knowledge-document chunk."""

    __tablename__ = "knowledge_chunks"

    __table_args__ = (
        CheckConstraint(
            "chunk_index >= 0",
            name="ck_knowledge_chunks_chunk_index",
        ),
        CheckConstraint(
            "character_count > 0",
            name="ck_knowledge_chunks_character_count",
        ),
        CheckConstraint(
            "token_count IS NULL OR token_count >= 0",
            name="ck_knowledge_chunks_token_count",
        ),
        CheckConstraint(
            "char_length(trim(content)) > 0",
            name="ck_knowledge_chunks_content_not_empty",
        ),
        UniqueConstraint(
            "document_id",
            "chunk_index",
            name="uq_knowledge_chunks_document_chunk_index",
        ),
        Index(
            "ix_knowledge_chunks_document_index",
            "document_id",
            "chunk_index",
        ),
        Index(
            "ix_knowledge_chunks_organization_document",
            "organization_id",
            "document_id",
        ),
        Index(
            "ix_knowledge_chunks_connection_document",
            "connected_system_id",
            "document_id",
        ),
        Index(
            "ix_knowledge_chunks_embedding_hnsw",
            "embedding",
            postgresql_using="hnsw",
            postgresql_with={
                "m": 16,
                "ef_construction": 64,
            },
            postgresql_ops={
                "embedding": "vector_cosine_ops",
            },
            postgresql_where=text(
                "embedding IS NOT NULL"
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

    connected_system_id: Mapped[UUID | None] = mapped_column(
        ForeignKey(
            "connected_systems.id",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
    )

    document_id: Mapped[UUID] = mapped_column(
        ForeignKey(
            "knowledge_documents.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    chunk_index: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    content: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    character_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    token_count: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    section_title: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
    )

    content_checksum: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
    )

    embedding: Mapped[list[float] | None] = mapped_column(
        VECTOR(KNOWLEDGE_EMBEDDING_DIMENSION),
        nullable=True,
    )

    embedding_provider: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )

    embedding_model: Mapped[str | None] = mapped_column(
        String(150),
        nullable=True,
    )

    embedded_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    chunk_metadata: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )

    document: Mapped["KnowledgeDocument"] = relationship(
        back_populates="chunks",
    )

    def __repr__(self) -> str:
        return (
            f"KnowledgeChunk("
            f"id={self.id!r}, "
            f"document_id={self.document_id!r}, "
            f"chunk_index={self.chunk_index!r}, "
            f"embedded={self.embedding is not None!r}"
            f")"
        )