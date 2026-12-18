from abc import ABC, abstractmethod


class BaseEmbeddingProvider(ABC):
    """Define the interface implemented by embedding providers."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Return the embedding-provider identifier."""

    @property
    @abstractmethod
    def model_name(self) -> str:
        """Return the configured embedding-model name."""

    @property
    @abstractmethod
    def dimensions(self) -> int:
        """Return the number of dimensions in each embedding."""

    @abstractmethod
    async def embed_documents(
        self,
        texts: list[str],
    ) -> list[list[float]]:
        """Generate embeddings for document chunks."""

    @abstractmethod
    async def embed_query(
        self,
        text: str,
    ) -> list[float]:
        """Generate an embedding for a search query."""