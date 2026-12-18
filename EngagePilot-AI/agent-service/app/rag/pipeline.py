from dataclasses import dataclass
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.rag.generation import (
    generate_rag_and_tool_answer,
    generate_rag_answer,
)
from app.rag.retrieval import (
    RetrievedKnowledgeChunk,
    retrieve_knowledge_chunks,
)


@dataclass(frozen=True)
class RAGPipelineResult:
    """Represent one completed RAG retrieval/generation run."""

    query: str
    answer: str | None
    matches: list[RetrievedKnowledgeChunk]


def normalize_rag_query(
    query: str,
) -> str:
    """Normalize the customer query used for retrieval."""

    return " ".join(
        query.split()
    )


async def run_rag_pipeline(
    session: AsyncSession,
    *,
    organization_id: UUID,
    connected_system_id: UUID | None,
    query: str,
    latest_message: str,
    history: list[dict[str, str]],
    response_language: str,
) -> RAGPipelineResult:
    """Retrieve knowledge and generate a grounded answer."""

    normalized_query = normalize_rag_query(
        query
    )

    matches = await retrieve_knowledge_chunks(
        session,
        organization_id=organization_id,
        query=normalized_query,
        connected_system_id=connected_system_id,
    )

    if not matches:
        return RAGPipelineResult(
            query=normalized_query,
            answer=None,
            matches=[],
        )

    answer = await generate_rag_answer(
        latest_message=latest_message,
        history=history,
        response_language=response_language,
        matches=matches,
    )

    return RAGPipelineResult(
        query=normalized_query,
        answer=answer,
        matches=matches,
    )


async def run_rag_and_tool_pipeline(
    session: AsyncSession,
    *,
    organization_id: UUID,
    connected_system_id: UUID | None,
    query: str,
    latest_message: str,
    history: list[dict[str, str]],
    response_language: str,
    capability_key: str,
    tool_output: dict[str, Any],
) -> RAGPipelineResult:
    """Retrieve knowledge and combine it with a tool result."""

    normalized_query = normalize_rag_query(
        query
    )

    matches = await retrieve_knowledge_chunks(
        session,
        organization_id=organization_id,
        query=normalized_query,
        connected_system_id=connected_system_id,
    )

    if not matches:
        return RAGPipelineResult(
            query=normalized_query,
            answer=None,
            matches=[],
        )

    answer = await generate_rag_and_tool_answer(
        latest_message=latest_message,
        history=history,
        response_language=response_language,
        capability_key=capability_key,
        tool_output=tool_output,
        matches=matches,
    )

    return RAGPipelineResult(
        query=normalized_query,
        answer=answer,
        matches=matches,
    )
