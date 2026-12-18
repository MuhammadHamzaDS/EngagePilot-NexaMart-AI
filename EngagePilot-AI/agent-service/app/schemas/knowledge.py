from datetime import datetime
from typing import Any, Literal, Self
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


KnowledgeDocumentSourceType = Literal[
    "manual_text",
    "faq",
    "uploaded_file",
    "connector_import",
    "url",
]

ManualKnowledgeSourceType = Literal[
    "manual_text",
    "faq",
]

KnowledgeDocumentStatus = Literal[
    "pending",
    "processing",
    "ready",
    "failed",
    "archived",
]


class KnowledgeDocumentCreate(BaseModel):
    """Create a manual-text or FAQ knowledge document."""

    connected_system_id: UUID | None = None

    title: str = Field(
        min_length=1,
        max_length=255,
    )

    source_type: ManualKnowledgeSourceType

    content: str | None = Field(
        default=None,
        max_length=2_000_000,
    )

    question: str | None = Field(
        default=None,
        max_length=10_000,
    )

    answer: str | None = Field(
        default=None,
        max_length=100_000,
    )

    language_code: str = Field(
        default="auto",
        min_length=2,
        max_length=30,
    )

    document_metadata: dict[str, Any] = Field(
        default_factory=dict,
    )

    @field_validator(
        "title",
        "language_code",
        mode="before",
    )
    @classmethod
    def normalize_short_text(
        cls,
        value: Any,
    ) -> Any:
        """Normalize short textual values."""

        if not isinstance(value, str):
            return value

        normalized_value = " ".join(value.split())

        return normalized_value or None

    @field_validator(
        "content",
        "question",
        "answer",
        mode="before",
    )
    @classmethod
    def normalize_optional_content(
        cls,
        value: Any,
    ) -> Any:
        """Strip content while preserving paragraphs."""

        if not isinstance(value, str):
            return value

        normalized_value = value.strip()

        return normalized_value or None

    @model_validator(mode="after")
    def validate_source_content(
        self,
    ) -> Self:
        """Validate fields required by the source type."""

        if self.source_type == "manual_text":
            if not self.content:
                raise ValueError(
                    "Manual-text documents require content."
                )

            self.question = None
            self.answer = None

        if self.source_type == "faq":
            if not self.question or not self.answer:
                raise ValueError(
                    "FAQ documents require both "
                    "question and answer."
                )

            self.content = None

        return self


class KnowledgeDocumentUpdate(BaseModel):
    """Update editable document information."""

    title: str | None = Field(
        default=None,
        min_length=1,
        max_length=255,
    )

    language_code: str | None = Field(
        default=None,
        min_length=2,
        max_length=30,
    )

    document_metadata: dict[str, Any] | None = None

    @field_validator(
        "title",
        "language_code",
        mode="before",
    )
    @classmethod
    def normalize_optional_text(
        cls,
        value: Any,
    ) -> Any:
        """Normalize optional update values."""

        if not isinstance(value, str):
            return value

        normalized_value = " ".join(value.split())

        return normalized_value or None


class KnowledgeDocumentRead(BaseModel):
    """Knowledge document returned by the API."""

    id: UUID

    organization_id: UUID
    connected_system_id: UUID | None

    title: str
    source_type: KnowledgeDocumentSourceType
    status: KnowledgeDocumentStatus

    content_type: str
    original_filename: str | None
    source_uri: str | None

    language_code: str
    checksum: str | None

    chunk_count: int
    version: int
    is_active: bool

    processing_error: str | None
    document_metadata: dict[str, Any]

    processed_at: datetime | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(
        from_attributes=True,
    )


class KnowledgeChunkRead(BaseModel):
    """Knowledge chunk returned by the API."""

    id: UUID

    organization_id: UUID
    connected_system_id: UUID | None
    document_id: UUID

    chunk_index: int
    content: str

    character_count: int
    token_count: int | None
    section_title: str | None

    content_checksum: str

    embedding_provider: str | None
    embedding_model: str | None
    embedded_at: datetime | None

    chunk_metadata: dict[str, Any]

    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(
        from_attributes=True,
    )


class KnowledgeSearchRequest(BaseModel):
    """Semantic knowledge-search request."""

    query: str = Field(
        min_length=2,
        max_length=5000,
    )

    connected_system_id: UUID | None = None

    limit: int = Field(
        default=5,
        ge=1,
        le=20,
    )

    max_distance: float | None = Field(
        default=None,
        ge=0.0,
        le=2.0,
    )

    @field_validator(
        "query",
        mode="before",
    )
    @classmethod
    def normalize_query(
        cls,
        value: Any,
    ) -> Any:
        """Normalize a semantic-search query."""

        if not isinstance(value, str):
            return value

        return " ".join(value.split())


class KnowledgeSearchMatchRead(BaseModel):
    """One semantic-search result."""

    chunk_id: UUID
    document_id: UUID

    document_title: str
    source_type: KnowledgeDocumentSourceType

    chunk_index: int
    content: str

    cosine_distance: float
    similarity_score: float


class KnowledgeSearchResponse(BaseModel):
    """Semantic-search response."""

    query: str
    match_count: int
    matches: list[KnowledgeSearchMatchRead]