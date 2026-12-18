class RAGValidationError(ValueError):
    """Raised when RAG input or configuration is invalid."""


class RAGChunkingError(RuntimeError):
    """Raised when document text cannot be split into chunks."""


class RAGIngestionError(RuntimeError):
    """Raised when document ingestion cannot be completed."""


class RAGEmbeddingConfigurationError(RuntimeError):
    """Raised when the embedding provider is misconfigured."""


class RAGEmbeddingProviderError(RuntimeError):
    """Raised when the embedding provider request fails."""


class UnsupportedEmbeddingProviderError(RuntimeError):
    """Raised when an unsupported embedding provider is selected."""


class RAGRetrievalError(RuntimeError):
    """Raised when semantic knowledge retrieval fails."""


class RAGGenerationError(RuntimeError):
    """Raised when a grounded RAG response cannot be generated."""


class RAGFileTooLargeError(RAGValidationError):
    """Raised when an uploaded knowledge file exceeds its size limit."""


class RAGUnsupportedFileTypeError(RAGValidationError):
    """Raised when an uploaded knowledge file type is unsupported."""


class RAGFileExtractionError(RAGIngestionError):
    """Raised when text cannot be extracted from an uploaded file."""
