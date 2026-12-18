from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.rag.embeddings import (
    get_embedding_provider,
)
from app.rag.exceptions import (
    RAGRetrievalError,
    RAGValidationError,
)
from app.repositories.knowledge_chunk import (
    knowledge_chunk_repository,
)


@dataclass(frozen=True)
class RetrievedKnowledgeChunk:
    """Represent one chunk retrieved through vector search."""

    chunk_id: UUID
    document_id: UUID

    document_title: str
    source_type: str

    chunk_index: int
    content: str

    cosine_distance: float
    similarity_score: float


async def retrieve_knowledge_chunks(
    session: AsyncSession,
    *,
    organization_id: UUID,
    query: str,
    connected_system_id: UUID | None,
    limit: int | None = None,
    max_distance: float | None = None,
) -> list[RetrievedKnowledgeChunk]:
    """Embed a query and retrieve semantically similar chunks."""

    normalized_query = " ".join(
        query.split()
    )

    if len(normalized_query) < 2:
        raise RAGValidationError(
            "Knowledge search query is too short."
        )

    resolved_limit = (
        limit
        if limit is not None
        else settings.rag_retrieval_top_k
    )

    if resolved_limit < 1 or resolved_limit > 20:
        raise RAGValidationError(
            "Knowledge retrieval limit "
            "must be between 1 and 20."
        )

    resolved_max_distance = (
        max_distance
        if max_distance is not None
        else settings.rag_max_cosine_distance
    )

    if not 0.0 <= resolved_max_distance <= 2.0:
        raise RAGValidationError(
            "Maximum cosine distance "
            "must be between 0 and 2."
        )

    try:
        embedding_provider = (
            get_embedding_provider()
        )

        query_embedding = (
            await embedding_provider.embed_query(
                normalized_query
            )
        )

        rows = (
            await knowledge_chunk_repository
            .similarity_search(
                session,
                organization_id=organization_id,
                query_embedding=query_embedding,
                connected_system_id=(
                    connected_system_id
                ),
                limit=resolved_limit,
                max_distance=resolved_max_distance,
            )
        )

    except RAGValidationError:
        raise

    except Exception as exc:
        raise RAGRetrievalError(
            "Semantic knowledge retrieval failed."
        ) from exc

    matches: list[RetrievedKnowledgeChunk] = []

    for (
        chunk,
        document_title,
        source_type,
        cosine_distance,
    ) in rows:
        similarity_score = max(
            0.0,
            min(
                1.0,
                1.0 - cosine_distance,
            ),
        )

        matches.append(
            RetrievedKnowledgeChunk(
                chunk_id=chunk.id,
                document_id=chunk.document_id,
                document_title=document_title,
                source_type=source_type,
                chunk_index=chunk.chunk_index,
                content=chunk.content,
                cosine_distance=cosine_distance,
                similarity_score=similarity_score,
            )
        )

    return matches     