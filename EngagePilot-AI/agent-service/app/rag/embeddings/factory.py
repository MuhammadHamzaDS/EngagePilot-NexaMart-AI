from functools import lru_cache

from app.core.config import settings
from app.rag.embeddings.base import (
    BaseEmbeddingProvider,
)
from app.rag.embeddings.cohere_provider import (
    CohereEmbeddingProvider,
)
from app.rag.exceptions import (
    UnsupportedEmbeddingProviderError,
)


@lru_cache
def get_embedding_provider() -> BaseEmbeddingProvider:
    """Return the configured embedding provider."""

    provider_name = (
        settings.embedding_provider
        .strip()
        .lower()
    )

    if provider_name == "cohere":
        return CohereEmbeddingProvider()

    raise UnsupportedEmbeddingProviderError(
        f"Unsupported embedding provider: "
        f"{provider_name}"
    )