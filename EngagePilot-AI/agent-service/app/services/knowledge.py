import logging
from datetime import UTC, datetime
from pathlib import PurePosixPath
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.knowledge_chunk import KnowledgeChunk
from app.models.knowledge_document import KnowledgeDocument
from app.rag.embeddings import get_embedding_provider
from app.rag.exceptions import (
    RAGChunkingError,
    RAGEmbeddingConfigurationError,
    RAGEmbeddingProviderError,
    RAGFileExtractionError,
    RAGFileTooLargeError,
    RAGRetrievalError,
    RAGUnsupportedFileTypeError,
    RAGValidationError,
)
from app.rag.ingestion import (
    build_faq_text,
    build_manual_text,
    calculate_text_checksum,
    prepare_document_chunks,
)
from app.rag.loaders import (
    extract_uploaded_knowledge_file,
)
from app.rag.retrieval import (
    RetrievedKnowledgeChunk,
    retrieve_knowledge_chunks,
)
from app.repositories.connected_system import (
    connected_system_repository,
)
from app.repositories.knowledge_chunk import (
    knowledge_chunk_repository,
)
from app.repositories.knowledge_document import (
    knowledge_document_repository,
)
from app.repositories.organization import (
    organization_repository,
)
from app.schemas.knowledge import (
    KnowledgeDocumentCreate,
    KnowledgeDocumentUpdate,
    KnowledgeSearchRequest,
)


logger = logging.getLogger(__name__)


class KnowledgeDocumentNotFoundError(Exception):
    """Raised when a knowledge document does not exist."""


class KnowledgeOrganizationNotFoundError(Exception):
    """Raised when an organization does not exist."""


class KnowledgeConnectionNotFoundError(Exception):
    """Raised when a connected system does not exist."""


class KnowledgeValidationError(Exception):
    """Raised when knowledge data is invalid."""


class KnowledgeProcessingError(Exception):
    """Raised when document ingestion fails."""


class KnowledgeEmbeddingError(Exception):
    """Raised when document embedding generation fails."""


class KnowledgeSearchError(Exception):
    """Raised when semantic knowledge search fails."""


class KnowledgeFileTooLargeError(Exception):
    """Raised when an uploaded knowledge file is too large."""


class KnowledgeUnsupportedFileTypeError(Exception):
    """Raised when an uploaded knowledge file type is unsupported."""


class KnowledgeFileExtractionError(Exception):
    """Raised when text cannot be extracted from a file."""


class KnowledgeService:
    """Manage documents, ingestion, embeddings and retrieval."""

    async def create_document(
        self,
        session: AsyncSession,
        *,
        organization_id: UUID,
        payload: KnowledgeDocumentCreate,
    ) -> KnowledgeDocument:
        """Create, chunk and embed a manual or FAQ document."""

        organization = await organization_repository.get_by_id(
            session,
            organization_id,
        )

        if organization is None:
            raise KnowledgeOrganizationNotFoundError(
                "Organization was not found."
            )

        await self._validate_connected_system(
            session,
            organization_id=organization.id,
            connected_system_id=payload.connected_system_id,
        )

        source_text = self._build_source_text(
            payload
        )

        self._validate_document_character_count(
            source_text
        )

        checksum = calculate_text_checksum(
            source_text
        )

        document_metadata = {
            **payload.document_metadata,
            "ingestion_method": "api",
        }

        if payload.source_type == "faq":
            document_metadata = {
                **document_metadata,
                "faq_question": payload.question,
            }

        document = await knowledge_document_repository.create(
            session,
            organization_id=organization.id,
            connected_system_id=payload.connected_system_id,
            title=payload.title,
            source_type=payload.source_type,
            content_type="text/plain",
            language_code=payload.language_code,
            raw_text=source_text,
            checksum=checksum,
            document_metadata=document_metadata,
        )

        await session.commit()
        await session.refresh(
            document
        )

        return document

    async def create_uploaded_document(
        self,
        session: AsyncSession,
        *,
        organization_id: UUID,
        connected_system_id: UUID | None,
        file_bytes: bytes,
        filename: str,
        declared_content_type: str | None,
        title: str | None,
        language_code: str,
        document_metadata: dict[str, Any],
    ) -> KnowledgeDocument:
        """Extract, save, chunk and embed an uploaded knowledge file."""

        organization = await organization_repository.get_by_id(
            session,
            organization_id,
        )

        if organization is None:
            raise KnowledgeOrganizationNotFoundError(
                "Organization was not found."
            )

        await self._validate_connected_system(
            session,
            organization_id=organization.id,
            connected_system_id=connected_system_id,
        )

        try:
            extracted_file = extract_uploaded_knowledge_file(
                file_bytes=file_bytes,
                filename=filename,
                declared_content_type=declared_content_type,
            )

        except RAGFileTooLargeError as exc:
            raise KnowledgeFileTooLargeError(
                str(exc)
            ) from exc

        except RAGUnsupportedFileTypeError as exc:
            raise KnowledgeUnsupportedFileTypeError(
                str(exc)
            ) from exc

        except RAGFileExtractionError as exc:
            raise KnowledgeFileExtractionError(
                str(exc)
            ) from exc

        self._validate_document_character_count(
            extracted_file.text
        )

        resolved_title = self._resolve_uploaded_title(
            requested_title=title,
            filename=extracted_file.filename,
        )

        checksum = calculate_text_checksum(
            extracted_file.text
        )

        resolved_metadata = {
            **document_metadata,
            "ingestion_method": "file_upload",
            "file_extension": extracted_file.extension,
            "extraction": (
                extracted_file.extraction_metadata
            ),
        }

        document = await knowledge_document_repository.create(
            session,
            organization_id=organization.id,
            connected_system_id=connected_system_id,
            title=resolved_title,
            source_type="uploaded_file",
            content_type=extracted_file.content_type,
            language_code=language_code,
            raw_text=extracted_file.text,
            checksum=checksum,
            document_metadata=resolved_metadata,
            original_filename=extracted_file.filename,
        )

        await session.commit()
        await session.refresh(
            document
        )

        return document

    async def get_document(
        self,
        session: AsyncSession,
        document_id: UUID,
    ) -> KnowledgeDocument:
        """Return a knowledge document or raise an error."""

        document = (
            await knowledge_document_repository.get_by_id(
                session,
                document_id,
            )
        )

        if document is None:
            raise KnowledgeDocumentNotFoundError(
                "Knowledge document was not found."
            )

        return document

    async def list_documents(
        self,
        session: AsyncSession,
        *,
        organization_id: UUID,
        connected_system_id: UUID | None,
        document_status: str | None,
        include_archived: bool,
        offset: int,
        limit: int,
    ) -> list[KnowledgeDocument]:
        """Return organization knowledge documents."""

        organization = await organization_repository.get_by_id(
            session,
            organization_id,
        )

        if organization is None:
            raise KnowledgeOrganizationNotFoundError(
                "Organization was not found."
            )

        return (
            await knowledge_document_repository
            .list_by_organization(
                session,
                organization_id=organization_id,
                connected_system_id=connected_system_id,
                document_status=document_status,
                include_archived=include_archived,
                offset=offset,
                limit=limit,
            )
        )

    async def update_document(
        self,
        session: AsyncSession,
        *,
        document_id: UUID,
        payload: KnowledgeDocumentUpdate,
    ) -> KnowledgeDocument:
        """Update editable document fields."""

        document = await self.get_document(
            session,
            document_id,
        )

        update_data = payload.model_dump(
            exclude_unset=True
        )

        for field_name, field_value in update_data.items():
            setattr(
                document,
                field_name,
                field_value,
            )

        await session.commit()
        await session.refresh(
            document
        )

        return document

    async def archive_document(
        self,
        session: AsyncSession,
        *,
        document_id: UUID,
    ) -> None:
        """Soft archive a knowledge document."""

        document = await self.get_document(
            session,
            document_id,
        )

        if document.status == "archived":
            return

        document.status = "archived"
        document.is_active = False

        await session.commit()

    async def list_chunks(
        self,
        session: AsyncSession,
        *,
        document_id: UUID,
        offset: int,
        limit: int,
    ) -> list[KnowledgeChunk]:
        """Return chunks belonging to a document."""

        await self.get_document(
            session,
            document_id,
        )

        return (
            await knowledge_chunk_repository
            .list_by_document(
                session,
                document_id=document_id,
                offset=offset,
                limit=limit,
            )
        )

    async def process_document(
        self,
        session: AsyncSession,
        *,
        document_id: UUID,
    ) -> KnowledgeDocument:
        """Chunk and embed one knowledge document."""

        document = await self.get_document(
            session,
            document_id,
        )

        if document.status == "archived":
            raise KnowledgeValidationError(
                "Archived documents cannot be processed."
            )

        document.status = "processing"
        document.processing_error = None

        await session.commit()

        try:
            if not document.raw_text:
                raise KnowledgeValidationError(
                    "The document does not contain source text."
                )

            prepared_chunks = prepare_document_chunks(
                document.raw_text
            )

            embedding_provider = get_embedding_provider()

            embeddings = (
                await embedding_provider.embed_documents(
                    [
                        chunk.content
                        for chunk in prepared_chunks
                    ]
                )
            )

            if len(embeddings) != len(prepared_chunks):
                raise RAGEmbeddingProviderError(
                    "The number of embeddings does not "
                    "match the number of chunks."
                )

            embedded_at = datetime.now(
                UTC
            )

            await knowledge_chunk_repository.delete_by_document(
                session,
                document_id=document.id,
            )

            chunk_payloads = []

            for prepared_chunk, embedding in zip(
                prepared_chunks,
                embeddings,
                strict=True,
            ):
                chunk_payloads.append(
                    {
                        "organization_id": (
                            document.organization_id
                        ),
                        "connected_system_id": (
                            document.connected_system_id
                        ),
                        "document_id": document.id,
                        "chunk_index": (
                            prepared_chunk.chunk_index
                        ),
                        "content": (
                            prepared_chunk.content
                        ),
                        "character_count": (
                            prepared_chunk.character_count
                        ),
                        "token_count": None,
                        "section_title": None,
                        "content_checksum": (
                            prepared_chunk.content_checksum
                        ),
                        "embedding": embedding,
                        "embedding_provider": (
                            embedding_provider.provider_name
                        ),
                        "embedding_model": (
                            embedding_provider.model_name
                        ),
                        "embedded_at": embedded_at,
                        "chunk_metadata": {
                            "source_type": (
                                document.source_type
                            ),
                            "document_title": (
                                document.title
                            ),
                            "document_version": (
                                document.version
                            ),
                        },
                    }
                )

            await knowledge_chunk_repository.create_many(
                session,
                chunks=chunk_payloads,
            )

            document.status = "ready"
            document.chunk_count = len(
                chunk_payloads
            )
            document.processing_error = None
            document.processed_at = embedded_at

            document.document_metadata = {
                **document.document_metadata,
                "embedding_provider": (
                    embedding_provider.provider_name
                ),
                "embedding_model": (
                    embedding_provider.model_name
                ),
                "embedding_dimensions": (
                    embedding_provider.dimensions
                ),
                "embedded_at": (
                    embedded_at.isoformat()
                ),
            }

            await session.commit()
            await session.refresh(
                document
            )

            return document

        except (
            RAGEmbeddingConfigurationError,
            RAGEmbeddingProviderError,
        ) as exc:
            await self._mark_processing_failed(
                session,
                document_id=document_id,
                error_message=str(exc),
            )

            raise KnowledgeEmbeddingError(
                "Knowledge embeddings could not be generated."
            ) from exc

        except (
            RAGValidationError,
            RAGChunkingError,
            KnowledgeValidationError,
        ) as exc:
            await self._mark_processing_failed(
                session,
                document_id=document_id,
                error_message=str(exc),
            )

            raise KnowledgeProcessingError(
                "Knowledge document could not be processed."
            ) from exc

        except Exception as exc:
            logger.exception(
                "Unexpected RAG ingestion failure "
                "for document %s.",
                document_id,
            )

            await self._mark_processing_failed(
                session,
                document_id=document_id,
                error_message=(
                    "An unexpected document-ingestion "
                    "error occurred."
                ),
            )

            raise KnowledgeProcessingError(
                "Knowledge document could not be processed."
            ) from exc

    async def search_knowledge(
        self,
        session: AsyncSession,
        *,
        organization_id: UUID,
        payload: KnowledgeSearchRequest,
    ) -> list[RetrievedKnowledgeChunk]:
        """Run semantic search over organization knowledge."""

        organization = await organization_repository.get_by_id(
            session,
            organization_id,
        )

        if organization is None:
            raise KnowledgeOrganizationNotFoundError(
                "Organization was not found."
            )

        await self._validate_connected_system(
            session,
            organization_id=organization.id,
            connected_system_id=payload.connected_system_id,
        )

        try:
            return await retrieve_knowledge_chunks(
                session,
                organization_id=organization.id,
                query=payload.query,
                connected_system_id=(
                    payload.connected_system_id
                ),
                limit=payload.limit,
                max_distance=payload.max_distance,
            )

        except RAGValidationError as exc:
            raise KnowledgeValidationError(
                str(exc)
            ) from exc

        except (
            RAGRetrievalError,
            RAGEmbeddingConfigurationError,
            RAGEmbeddingProviderError,
        ) as exc:
            raise KnowledgeSearchError(
                "Knowledge search could not be completed."
            ) from exc

    async def _validate_connected_system(
        self,
        session: AsyncSession,
        *,
        organization_id: UUID,
        connected_system_id: UUID | None,
    ) -> None:
        """Validate an optional connected-system scope."""

        if connected_system_id is None:
            return

        connection = (
            await connected_system_repository.get_by_id(
                session,
                connected_system_id,
            )
        )

        if connection is None:
            raise KnowledgeConnectionNotFoundError(
                "Connected system was not found."
            )

        if connection.organization_id != organization_id:
            raise KnowledgeValidationError(
                "The connected system does not belong "
                "to this organization."
            )

        if not connection.is_active:
            raise KnowledgeValidationError(
                "Knowledge cannot use a disabled connection."
            )

    async def _mark_processing_failed(
        self,
        session: AsyncSession,
        *,
        document_id: UUID,
        error_message: str,
    ) -> None:
        """Mark document processing as failed."""

        await session.rollback()

        document = (
            await knowledge_document_repository.get_by_id(
                session,
                document_id,
            )
        )

        if document is None:
            return

        document.status = "failed"
        document.processing_error = error_message[:2000]
        document.processed_at = datetime.now(
            UTC
        )

        await session.commit()

    @staticmethod
    def _build_source_text(
        payload: KnowledgeDocumentCreate,
    ) -> str:
        """Build source text using RAG ingestion utilities."""

        try:
            if payload.source_type == "manual_text":
                if payload.content is None:
                    raise KnowledgeValidationError(
                        "Manual knowledge content is required."
                    )

                return build_manual_text(
                    payload.content
                )

            if payload.source_type == "faq":
                if (
                    payload.question is None
                    or payload.answer is None
                ):
                    raise KnowledgeValidationError(
                        "FAQ question and answer are required."
                    )

                return build_faq_text(
                    question=payload.question,
                    answer=payload.answer,
                )

        except RAGValidationError as exc:
            raise KnowledgeValidationError(
                str(exc)
            ) from exc

        raise KnowledgeValidationError(
            "Unsupported manual knowledge source type."
        )

    @staticmethod
    def _validate_document_character_count(
        text: str,
    ) -> None:
        """Reject extracted text that exceeds the RAG limit."""

        if len(text) > settings.rag_max_document_characters:
            raise KnowledgeValidationError(
                "Knowledge document exceeds the maximum "
                "allowed character count."
            )

    @staticmethod
    def _resolve_uploaded_title(
        *,
        requested_title: str | None,
        filename: str,
    ) -> str:
        """Return a normalized title for an uploaded document."""

        if requested_title is not None:
            normalized_title = " ".join(
                requested_title.split()
            )

            if normalized_title:
                return normalized_title[:255]

        filename_stem = PurePosixPath(
            filename
        ).stem

        normalized_stem = " ".join(
            filename_stem
            .replace("_", " ")
            .replace("-", " ")
            .split()
        )

        return (
            normalized_stem[:255]
            or "Uploaded knowledge document"
        )


knowledge_service = KnowledgeService()
