from typing import Any
from uuid import UUID

from sqlalchemy import (
    delete,
    or_,
    select,
)
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.knowledge_chunk import KnowledgeChunk
from app.models.knowledge_document import KnowledgeDocument


KnowledgeSimilarityRow = tuple[
    KnowledgeChunk,
    str,
    str,
    float,
]


class KnowledgeChunkRepository:
    """Provide database operations for knowledge chunks."""

    async def create_many(
        self,
        session: AsyncSession,
        *,
        chunks: list[dict[str, Any]],
    ) -> list[KnowledgeChunk]:
        """Create multiple knowledge chunks without committing."""

        chunk_records = [
            KnowledgeChunk(**chunk)
            for chunk in chunks
        ]

        session.add_all(chunk_records)

        await session.flush()

        return chunk_records

    async def list_by_document(
        self,
        session: AsyncSession,
        *,
        document_id: UUID,
        offset: int,
        limit: int,
    ) -> list[KnowledgeChunk]:
        """Return chunks in document order."""

        statement = (
            select(KnowledgeChunk)
            .where(
                KnowledgeChunk.document_id
                == document_id
            )
            .order_by(
                KnowledgeChunk.chunk_index.asc()
            )
            .offset(offset)
            .limit(limit)
        )

        result = await session.execute(statement)

        return list(result.scalars().all())

    async def similarity_search(
        self,
        session: AsyncSession,
        *,
        organization_id: UUID,
        query_embedding: list[float],
        connected_system_id: UUID | None,
        limit: int,
        max_distance: float | None,
    ) -> list[KnowledgeSimilarityRow]:
        """Return chunks ordered by cosine distance."""

        distance_expression = (
            KnowledgeChunk.embedding.cosine_distance(
                query_embedding
            )
        )

        statement = (
            select(
                KnowledgeChunk,
                KnowledgeDocument.title,
                KnowledgeDocument.source_type,
                distance_expression.label(
                    "cosine_distance"
                ),
            )
            .join(
                KnowledgeDocument,
                KnowledgeDocument.id
                == KnowledgeChunk.document_id,
            )
            .where(
                KnowledgeChunk.organization_id
                == organization_id,
                KnowledgeChunk.embedding.is_not(None),
                KnowledgeDocument.organization_id
                == organization_id,
                KnowledgeDocument.status == "ready",
                KnowledgeDocument.is_active.is_(True),
            )
        )

        if connected_system_id is not None:
            statement = statement.where(
                or_(
                    KnowledgeDocument.connected_system_id
                    == connected_system_id,
                    KnowledgeDocument.connected_system_id
                    .is_(None),
                )
            )

        if max_distance is not None:
            statement = statement.where(
                distance_expression <= max_distance
            )

        statement = (
            statement
            .order_by(
                distance_expression.asc()
            )
            .limit(limit)
        )

        result = await session.execute(statement)

        rows: list[KnowledgeSimilarityRow] = []

        for row in result.all():
            rows.append(
                (
                    row[0],
                    str(row[1]),
                    str(row[2]),
                    float(row[3]),
                )
            )

        return rows

    async def delete_by_document(
        self,
        session: AsyncSession,
        *,
        document_id: UUID,
    ) -> None:
        """Delete all chunks belonging to a document."""

        statement = delete(
            KnowledgeChunk
        ).where(
            KnowledgeChunk.document_id
            == document_id
        )

        await session.execute(statement)


knowledge_chunk_repository = KnowledgeChunkRepository()