from langchain_text_splitters import (
    RecursiveCharacterTextSplitter,
)

from app.core.config import settings
from app.rag.exceptions import (
    RAGChunkingError,
    RAGValidationError,
)


def validate_chunking_configuration() -> None:
    """Validate configured RAG chunking values."""

    if settings.rag_chunk_size < 100:
        raise RAGValidationError(
            "RAG chunk size must be at least 100 characters."
        )

    if settings.rag_chunk_overlap < 0:
        raise RAGValidationError(
            "RAG chunk overlap cannot be negative."
        )

    if (
        settings.rag_chunk_overlap
        >= settings.rag_chunk_size
    ):
        raise RAGValidationError(
            "RAG chunk overlap must be smaller "
            "than the chunk size."
        )


def split_document_text(
    text: str,
) -> list[str]:
    """Split normalized document text into searchable chunks."""

    validate_chunking_configuration()

    normalized_text = text.strip()

    if not normalized_text:
        raise RAGValidationError(
            "Knowledge document text cannot be empty."
        )

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=settings.rag_chunk_size,
        chunk_overlap=settings.rag_chunk_overlap,
        length_function=len,
        separators=[
            "\n\n",
            "\n",
            ". ",
            "? ",
            "! ",
            "۔ ",
            "؟ ",
            " ",
            "",
        ],
        keep_separator=True,
    )

    chunks = [
        chunk.strip()
        for chunk in splitter.split_text(
            normalized_text
        )
        if chunk.strip()
    ]

    if not chunks:
        raise RAGChunkingError(
            "No chunks could be created from the document."
        )

    return chunks