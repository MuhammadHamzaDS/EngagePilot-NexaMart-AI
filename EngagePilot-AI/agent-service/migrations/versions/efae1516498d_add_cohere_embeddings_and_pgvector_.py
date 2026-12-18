"""Add Cohere embeddings and pgvector search.

Revision ID: efae1516498d
Revises: 726ab22d21f6
Create Date: 2026-08-04 20:38:11.053258
"""

from typing import Sequence, Union

from alembic import op
from pgvector.sqlalchemy import VECTOR
import sqlalchemy as sa


# Revision identifiers used by Alembic.
revision: str = "efae1516498d"

down_revision: Union[
    str,
    Sequence[str],
    None,
] = "726ab22d21f6"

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


KNOWLEDGE_EMBEDDING_DIMENSION = 1024

EMBEDDING_INDEX_NAME = (
    "ix_knowledge_chunks_embedding_hnsw"
)


def upgrade() -> None:
    """Add vector embeddings and semantic-search index."""

    # The pgvector extension must exist before a VECTOR column
    # or vector index can be created.
    op.execute(
        sa.text(
            "CREATE EXTENSION IF NOT EXISTS vector"
        )
    )

    op.add_column(
        "knowledge_chunks",
        sa.Column(
            "embedding",
            VECTOR(KNOWLEDGE_EMBEDDING_DIMENSION),
            nullable=True,
        ),
    )

    op.add_column(
        "knowledge_chunks",
        sa.Column(
            "embedding_provider",
            sa.String(length=50),
            nullable=True,
        ),
    )

    op.add_column(
        "knowledge_chunks",
        sa.Column(
            "embedding_model",
            sa.String(length=150),
            nullable=True,
        ),
    )

    op.add_column(
        "knowledge_chunks",
        sa.Column(
            "embedded_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )

    op.create_index(
        EMBEDDING_INDEX_NAME,
        "knowledge_chunks",
        ["embedding"],
        unique=False,
        postgresql_using="hnsw",
        postgresql_with={
            "m": 16,
            "ef_construction": 64,
        },
        postgresql_ops={
            "embedding": "vector_cosine_ops",
        },
        postgresql_where=sa.text(
            "embedding IS NOT NULL"
        ),
    )


def downgrade() -> None:
    """Remove vector embeddings and semantic-search index."""

    op.drop_index(
        EMBEDDING_INDEX_NAME,
        table_name="knowledge_chunks",
    )

    op.drop_column(
        "knowledge_chunks",
        "embedded_at",
    )

    op.drop_column(
        "knowledge_chunks",
        "embedding_model",
    )

    op.drop_column(
        "knowledge_chunks",
        "embedding_provider",
    )

    op.drop_column(
        "knowledge_chunks",
        "embedding",
    )

    # Do not drop the vector extension here.
    # Other tables or applications may also depend on it.