import json
from typing import Annotated, Any
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Response,
    UploadFile,
    status,
)
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import CurrentUser
from app.api.dependencies.organization_access import (
    ORGANIZATION_MANAGE_ROLES,
    ORGANIZATION_READ_ROLES,
    require_organization_roles,
)
from app.core.config import settings
from app.db.session import get_database_session
from app.schemas.knowledge import (
    KnowledgeChunkRead,
    KnowledgeDocumentCreate,
    KnowledgeDocumentRead,
    KnowledgeDocumentStatus,
    KnowledgeDocumentUpdate,
    KnowledgeSearchMatchRead,
    KnowledgeSearchRequest,
    KnowledgeSearchResponse,
)
from app.schemas.knowledge_tasks import (
    KnowledgeDocumentQueuedResponse,
)
from app.services.knowledge import (
    KnowledgeConnectionNotFoundError,
    KnowledgeDocumentNotFoundError,
    KnowledgeFileExtractionError,
    KnowledgeFileTooLargeError,
    KnowledgeOrganizationNotFoundError,
    KnowledgeSearchError,
    KnowledgeUnsupportedFileTypeError,
    KnowledgeValidationError,
    knowledge_service,
)

from app.tasks.dispatch import (
    KnowledgeTaskConflictError,
    KnowledgeTaskDispatchError,
    KnowledgeTaskValidationError,
    enqueue_knowledge_document,
)


router = APIRouter(
    tags=["Knowledge Base"],
)


@router.post(
    "/organizations/{organization_id}/knowledge/documents/",
    response_model=KnowledgeDocumentQueuedResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Create and queue a knowledge document",
)
async def create_knowledge_document(
    organization_id: UUID,
    payload: KnowledgeDocumentCreate,
    current_user: CurrentUser,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> KnowledgeDocumentQueuedResponse:
    """Create a manual-text or FAQ document and queue processing."""

    await require_organization_roles(
        session,
        organization_id=organization_id,
        current_user=current_user,
        roles=ORGANIZATION_MANAGE_ROLES,
    )

    try:
        document = await knowledge_service.create_document(
            session,
            organization_id=organization_id,
            payload=payload,
        )

        task_id = await enqueue_knowledge_document(
            session,
            document=document,
        )

    except KnowledgeOrganizationNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except KnowledgeConnectionNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except KnowledgeValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    except KnowledgeTaskValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    except KnowledgeTaskConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    except KnowledgeTaskDispatchError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    return _build_queued_response(
        document=document,
        task_id=task_id,
    )


@router.post(
    "/organizations/{organization_id}/knowledge/documents/upload/",
    response_model=KnowledgeDocumentQueuedResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Upload and queue a knowledge document",
)
async def upload_knowledge_document(
    organization_id: UUID,
    current_user: CurrentUser,
    file: Annotated[
        UploadFile,
        File(
            description=(
                "TXT, Markdown, PDF, or DOCX knowledge file."
            )
        ),
    ],
    connected_system_id: Annotated[
        UUID | None,
        Form(),
    ] = None,
    title: Annotated[
        str | None,
        Form(
            min_length=1,
            max_length=255,
        ),
    ] = None,
    language_code: Annotated[
        str,
        Form(
            min_length=2,
            max_length=30,
        ),
    ] = "auto",
    document_metadata_json: Annotated[
        str | None,
        Form(
            max_length=20_000,
        ),
    ] = None,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> KnowledgeDocumentQueuedResponse:
    """Extract an uploaded file and queue chunking and embeddings."""

    await require_organization_roles(
        session,
        organization_id=organization_id,
        current_user=current_user,
        roles=ORGANIZATION_MANAGE_ROLES,
    )

    try:
        file_bytes = await file.read(
            settings.rag_max_upload_bytes + 1
        )

    finally:
        await file.close()

    if len(file_bytes) > settings.rag_max_upload_bytes:
        raise HTTPException(
            status_code=413,
            detail=(
                "Uploaded file exceeds the configured "
                "maximum size."
            ),
        )

    document_metadata = _parse_document_metadata(
        document_metadata_json
    )

    try:
        document = (
            await knowledge_service.create_uploaded_document(
                session,
                organization_id=organization_id,
                connected_system_id=connected_system_id,
                file_bytes=file_bytes,
                filename=file.filename or "",
                declared_content_type=file.content_type,
                title=title,
                language_code=language_code,
                document_metadata=document_metadata,
            )
        )

        task_id = await enqueue_knowledge_document(
            session,
            document=document,
        )

    except KnowledgeOrganizationNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except KnowledgeConnectionNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except KnowledgeFileTooLargeError as exc:
        raise HTTPException(
            status_code=413,
            detail=str(exc),
        ) from exc

    except KnowledgeUnsupportedFileTypeError as exc:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=str(exc),
        ) from exc

    except KnowledgeFileExtractionError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    except KnowledgeValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    except KnowledgeTaskValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    except KnowledgeTaskConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    except KnowledgeTaskDispatchError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    return _build_queued_response(
        document=document,
        task_id=task_id,
    )


@router.get(
    "/organizations/{organization_id}/knowledge/documents/",
    response_model=list[KnowledgeDocumentRead],
    summary="List knowledge documents",
)
async def list_knowledge_documents(
    organization_id: UUID,
    current_user: CurrentUser,
    connected_system_id: UUID | None = None,
    document_status: Annotated[
        KnowledgeDocumentStatus | None,
        Query(alias="status"),
    ] = None,
    include_archived: bool = False,
    offset: Annotated[
        int,
        Query(ge=0),
    ] = 0,
    limit: Annotated[
        int,
        Query(ge=1, le=100),
    ] = 50,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> list[KnowledgeDocumentRead]:
    """Return organization knowledge documents."""

    await require_organization_roles(
        session,
        organization_id=organization_id,
        current_user=current_user,
        roles=ORGANIZATION_READ_ROLES,
    )

    try:
        documents = await knowledge_service.list_documents(
            session,
            organization_id=organization_id,
            connected_system_id=connected_system_id,
            document_status=document_status,
            include_archived=include_archived,
            offset=offset,
            limit=limit,
        )

    except KnowledgeOrganizationNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return [
        KnowledgeDocumentRead.model_validate(
            document
        )
        for document in documents
    ]


@router.post(
    "/organizations/{organization_id}/knowledge/search/",
    response_model=KnowledgeSearchResponse,
    summary="Search organization knowledge",
)
async def search_organization_knowledge(
    organization_id: UUID,
    payload: KnowledgeSearchRequest,
    current_user: CurrentUser,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> KnowledgeSearchResponse:
    """Run multilingual semantic search over knowledge chunks."""

    await require_organization_roles(
        session,
        organization_id=organization_id,
        current_user=current_user,
        roles=ORGANIZATION_READ_ROLES,
    )

    try:
        matches = await knowledge_service.search_knowledge(
            session,
            organization_id=organization_id,
            payload=payload,
        )

    except KnowledgeOrganizationNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except KnowledgeConnectionNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except KnowledgeValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    except KnowledgeSearchError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc

    response_matches = [
        KnowledgeSearchMatchRead(
            chunk_id=match.chunk_id,
            document_id=match.document_id,
            document_title=match.document_title,
            source_type=match.source_type,
            chunk_index=match.chunk_index,
            content=match.content,
            cosine_distance=match.cosine_distance,
            similarity_score=match.similarity_score,
        )
        for match in matches
    ]

    return KnowledgeSearchResponse(
        query=payload.query,
        match_count=len(response_matches),
        matches=response_matches,
    )


@router.get(
    "/knowledge/documents/{document_id}/",
    response_model=KnowledgeDocumentRead,
    summary="Get a knowledge document",
)
async def get_knowledge_document(
    document_id: UUID,
    current_user: CurrentUser,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> KnowledgeDocumentRead:
    """Return one knowledge document."""

    try:
        document = await _get_authorized_document(
            session,
            document_id=document_id,
            current_user=current_user,
            roles=ORGANIZATION_READ_ROLES,
        )

    except KnowledgeDocumentNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return KnowledgeDocumentRead.model_validate(
        document
    )


@router.patch(
    "/knowledge/documents/{document_id}/",
    response_model=KnowledgeDocumentRead,
    summary="Update a knowledge document",
)
async def update_knowledge_document(
    document_id: UUID,
    payload: KnowledgeDocumentUpdate,
    current_user: CurrentUser,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> KnowledgeDocumentRead:
    """Update editable document information."""

    try:
        await _get_authorized_document(
            session,
            document_id=document_id,
            current_user=current_user,
            roles=ORGANIZATION_MANAGE_ROLES,
        )

        document = await knowledge_service.update_document(
            session,
            document_id=document_id,
            payload=payload,
        )

    except KnowledgeDocumentNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return KnowledgeDocumentRead.model_validate(
        document
    )


@router.post(
    "/knowledge/documents/{document_id}/process/",
    response_model=KnowledgeDocumentQueuedResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Queue knowledge document processing",
)
async def process_knowledge_document(
    document_id: UUID,
    current_user: CurrentUser,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> KnowledgeDocumentQueuedResponse:
    """Queue re-chunking and re-embedding for a document."""

    try:
        document = await _get_authorized_document(
            session,
            document_id=document_id,
            current_user=current_user,
            roles=ORGANIZATION_MANAGE_ROLES,
        )

        task_id = await enqueue_knowledge_document(
            session,
            document=document,
        )

    except KnowledgeDocumentNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except KnowledgeTaskValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    except KnowledgeTaskConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    except KnowledgeTaskDispatchError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    return _build_queued_response(
        document=document,
        task_id=task_id,
    )


@router.delete(
    "/knowledge/documents/{document_id}/",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Archive a knowledge document",
)
async def archive_knowledge_document(
    document_id: UUID,
    current_user: CurrentUser,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> Response:
    """Soft archive a knowledge document."""

    try:
        await _get_authorized_document(
            session,
            document_id=document_id,
            current_user=current_user,
            roles=ORGANIZATION_MANAGE_ROLES,
        )

        await knowledge_service.archive_document(
            session,
            document_id=document_id,
        )

    except KnowledgeDocumentNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return Response(
        status_code=status.HTTP_204_NO_CONTENT
    )


@router.get(
    "/knowledge/documents/{document_id}/chunks/",
    response_model=list[KnowledgeChunkRead],
    summary="List knowledge document chunks",
)
async def list_knowledge_document_chunks(
    document_id: UUID,
    current_user: CurrentUser,
    offset: Annotated[
        int,
        Query(ge=0),
    ] = 0,
    limit: Annotated[
        int,
        Query(ge=1, le=500),
    ] = 100,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> list[KnowledgeChunkRead]:
    """Return chunks belonging to a document."""

    try:
        await _get_authorized_document(
            session,
            document_id=document_id,
            current_user=current_user,
            roles=ORGANIZATION_READ_ROLES,
        )

        chunks = await knowledge_service.list_chunks(
            session,
            document_id=document_id,
            offset=offset,
            limit=limit,
        )

    except KnowledgeDocumentNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return [
        KnowledgeChunkRead.model_validate(
            chunk
        )
        for chunk in chunks
    ]



async def _get_authorized_document(
    session: AsyncSession,
    *,
    document_id: UUID,
    current_user: CurrentUser,
    roles: set[str],
) -> Any:
    """Return a document after enforcing access to its organization."""

    document = await knowledge_service.get_document(
        session,
        document_id,
    )

    await require_organization_roles(
        session,
        organization_id=document.organization_id,
        current_user=current_user,
        roles=roles,
    )

    return document


def _build_queued_response(
    *,
    document: Any,
    task_id: str,
) -> KnowledgeDocumentQueuedResponse:
    """Build the standard background-processing response."""

    return KnowledgeDocumentQueuedResponse(
        task_id=task_id,
        queue=settings.celery_knowledge_queue,
        status="queued",
        document=KnowledgeDocumentRead.model_validate(
            document
        ),
    )


def _parse_document_metadata(
    raw_metadata: str | None,
) -> dict[str, Any]:
    """Parse optional JSON metadata supplied in multipart form data."""

    if raw_metadata is None or not raw_metadata.strip():
        return {}

    try:
        parsed_metadata = json.loads(
            raw_metadata
        )

    except json.JSONDecodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                "document_metadata_json must contain "
                "a valid JSON object."
            ),
        ) from exc

    if not isinstance(parsed_metadata, dict):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                "document_metadata_json must be "
                "a JSON object."
            ),
        )

    return parsed_metadata