import hashlib
from dataclasses import dataclass

from app.rag.chunking import split_document_text
from app.rag.exceptions import RAGValidationError


@dataclass(frozen=True)
class PreparedKnowledgeChunk:
    """Represent one chunk prepared for database storage."""

    chunk_index: int
    content: str
    character_count: int
    content_checksum: str


def calculate_text_checksum(
    text: str,
) -> str:
    """Return a SHA-256 checksum for text."""

    return hashlib.sha256(
        text.encode("utf-8")
    ).hexdigest()


def build_manual_text(
    content: str,
) -> str:
    """Normalize a manually entered knowledge document."""

    normalized_content = content.strip()

    if not normalized_content:
        raise RAGValidationError(
            "Manual knowledge content cannot be empty."
        )

    return normalized_content


def build_faq_text(
    *,
    question: str,
    answer: str,
) -> str:
    """Build normalized document text from an FAQ pair."""

    normalized_question = question.strip()
    normalized_answer = answer.strip()

    if not normalized_question:
        raise RAGValidationError(
            "FAQ question cannot be empty."
        )

    if not normalized_answer:
        raise RAGValidationError(
            "FAQ answer cannot be empty."
        )

    return (
        f"Question: {normalized_question}\n\n"
        f"Answer: {normalized_answer}"
    )


def prepare_document_chunks(
    text: str,
) -> list[PreparedKnowledgeChunk]:
    """Split document text and prepare chunk metadata."""

    text_chunks = split_document_text(
        text
    )

    prepared_chunks: list[
        PreparedKnowledgeChunk
    ] = []

    for chunk_index, chunk_content in enumerate(
        text_chunks
    ):
        prepared_chunks.append(
            PreparedKnowledgeChunk(
                chunk_index=chunk_index,
                content=chunk_content,
                character_count=len(chunk_content),
                content_checksum=calculate_text_checksum(
                    chunk_content
                ),
            )
        )

    return prepared_chunks