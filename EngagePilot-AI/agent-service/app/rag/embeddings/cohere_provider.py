from typing import Any, Literal

import httpx

from app.core.config import settings
from app.rag.constants import (
    COHERE_EMBED_API_URL,
    COHERE_MAX_TEXTS_PER_REQUEST,
    KNOWLEDGE_EMBEDDING_DIMENSION,
)
from app.rag.embeddings.base import (
    BaseEmbeddingProvider,
)
from app.rag.exceptions import (
    RAGEmbeddingConfigurationError,
    RAGEmbeddingProviderError,
    RAGValidationError,
)


CohereInputType = Literal[
    "search_document",
    "search_query",
]


class CohereEmbeddingProvider(BaseEmbeddingProvider):
    """Generate multilingual embeddings through Cohere."""

    @property
    def provider_name(self) -> str:
        """Return the provider identifier."""

        return "cohere"

    @property
    def model_name(self) -> str:
        """Return the configured Cohere model."""

        return settings.cohere_embedding_model

    @property
    def dimensions(self) -> int:
        """Return the database vector dimension."""

        return KNOWLEDGE_EMBEDDING_DIMENSION

    def _get_api_key(self) -> str:
        """Return the configured Cohere API key."""

        if settings.cohere_api_key is None:
            raise RAGEmbeddingConfigurationError(
                "COHERE_API_KEY is not configured."
            )

        api_key = (
            settings.cohere_api_key
            .get_secret_value()
            .strip()
        )

        if not api_key:
            raise RAGEmbeddingConfigurationError(
                "COHERE_API_KEY is empty."
            )

        return api_key

    def _get_batch_size(self) -> int:
        """Return a validated Cohere request batch size."""

        batch_size = (
            settings.cohere_embedding_batch_size
        )

        if batch_size < 1:
            raise RAGEmbeddingConfigurationError(
                "COHERE_EMBEDDING_BATCH_SIZE "
                "must be at least 1."
            )

        if batch_size > COHERE_MAX_TEXTS_PER_REQUEST:
            raise RAGEmbeddingConfigurationError(
                "COHERE_EMBEDDING_BATCH_SIZE "
                f"cannot exceed "
                f"{COHERE_MAX_TEXTS_PER_REQUEST}."
            )

        return batch_size

    async def embed_documents(
        self,
        texts: list[str],
    ) -> list[list[float]]:
        """Generate search-document embeddings in batches."""

        normalized_texts = self._validate_texts(
            texts
        )

        batch_size = self._get_batch_size()

        all_embeddings: list[list[float]] = []

        for batch_start in range(
            0,
            len(normalized_texts),
            batch_size,
        ):
            text_batch = normalized_texts[
                batch_start:batch_start + batch_size
            ]

            batch_embeddings = await self._embed_texts(
                texts=text_batch,
                input_type="search_document",
            )

            all_embeddings.extend(
                batch_embeddings
            )

        if len(all_embeddings) != len(normalized_texts):
            raise RAGEmbeddingProviderError(
                "The embedding provider returned "
                "an unexpected number of vectors."
            )

        return all_embeddings

    async def embed_query(
        self,
        text: str,
    ) -> list[float]:
        """Generate one search-query embedding."""

        normalized_text = text.strip()

        if not normalized_text:
            raise RAGValidationError(
                "Embedding query cannot be empty."
            )

        embeddings = await self._embed_texts(
            texts=[normalized_text],
            input_type="search_query",
        )

        if len(embeddings) != 1:
            raise RAGEmbeddingProviderError(
                "The embedding provider did not "
                "return one query vector."
            )

        return embeddings[0]

    async def _embed_texts(
        self,
        *,
        texts: list[str],
        input_type: CohereInputType,
    ) -> list[list[float]]:
        """Call the Cohere Embed API."""

        request_payload = {
            "model": self.model_name,
            "texts": texts,
            "input_type": input_type,
            "embedding_types": ["float"],
            "truncate": "END",
        }

        request_headers = {
            "Authorization": (
                f"Bearer {self._get_api_key()}"
            ),
            "Content-Type": "application/json",
            "Accept": "application/json",
            "X-Client-Name": "EngagePilot-AI",
        }

        try:
            async with httpx.AsyncClient(
                timeout=(
                    settings
                    .cohere_embedding_timeout_seconds
                ),
                follow_redirects=False,
            ) as client:
                response = await client.post(
                    COHERE_EMBED_API_URL,
                    headers=request_headers,
                    json=request_payload,
                )

        except httpx.TimeoutException as exc:
            raise RAGEmbeddingProviderError(
                "The Cohere embedding request timed out."
            ) from exc

        except httpx.HTTPError as exc:
            raise RAGEmbeddingProviderError(
                "The Cohere embedding API "
                "could not be reached."
            ) from exc

        if not response.is_success:
            error_message = self._extract_error_message(
                response
            )

            raise RAGEmbeddingProviderError(
                "Cohere embedding request failed: "
                f"{error_message}"
            )

        try:
            response_payload = response.json()

        except ValueError as exc:
            raise RAGEmbeddingProviderError(
                "Cohere returned an invalid JSON response."
            ) from exc

        embeddings_container = response_payload.get(
            "embeddings"
        )

        if not isinstance(embeddings_container, dict):
            raise RAGEmbeddingProviderError(
                "Cohere response did not contain embeddings."
            )

        raw_embeddings = embeddings_container.get(
            "float"
        )

        if not isinstance(raw_embeddings, list):
            raise RAGEmbeddingProviderError(
                "Cohere response did not contain "
                "float embeddings."
            )

        validated_embeddings = [
            self._validate_embedding(vector)
            for vector in raw_embeddings
        ]

        if len(validated_embeddings) != len(texts):
            raise RAGEmbeddingProviderError(
                "Cohere returned a different number "
                "of vectors than requested."
            )

        return validated_embeddings

    def _validate_embedding(
        self,
        value: Any,
    ) -> list[float]:
        """Validate and normalize one returned vector."""

        if not isinstance(value, list):
            raise RAGEmbeddingProviderError(
                "An embedding vector was not a list."
            )

        if len(value) != self.dimensions:
            raise RAGEmbeddingProviderError(
                "Unexpected embedding dimensions. "
                f"Expected {self.dimensions}, "
                f"received {len(value)}."
            )

        try:
            return [
                float(component)
                for component in value
            ]

        except (
            TypeError,
            ValueError,
        ) as exc:
            raise RAGEmbeddingProviderError(
                "An embedding contained invalid values."
            ) from exc

    @staticmethod
    def _validate_texts(
        texts: list[str],
    ) -> list[str]:
        """Validate and normalize document texts."""

        if not texts:
            raise RAGValidationError(
                "At least one text is required "
                "for document embeddings."
            )

        normalized_texts: list[str] = []

        for text in texts:
            if not isinstance(text, str):
                raise RAGValidationError(
                    "Embedding text must be a string."
                )

            normalized_text = text.strip()

            if not normalized_text:
                raise RAGValidationError(
                    "Embedding text cannot be empty."
                )

            normalized_texts.append(
                normalized_text
            )

        return normalized_texts

    @staticmethod
    def _extract_error_message(
        response: httpx.Response,
    ) -> str:
        """Extract a safe error message from a failed response."""

        try:
            payload = response.json()

        except ValueError:
            return f"HTTP {response.status_code}"

        if isinstance(payload, dict):
            message = payload.get("message")

            if isinstance(message, str) and message.strip():
                return message.strip()[:500]

        return f"HTTP {response.status_code}"