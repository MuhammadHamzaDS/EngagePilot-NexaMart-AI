import asyncio
import logging
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from celery.exceptions import SoftTimeLimitExceeded
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool

from app.core.config import settings
from app.repositories.knowledge_document import (
    knowledge_document_repository,
)
from app.services.knowledge import (
    KnowledgeDocumentNotFoundError,
    KnowledgeEmbeddingError,
    KnowledgeProcessingError,
    KnowledgeValidationError,
    knowledge_service,
)
from app.tasks.celery_app import celery_app
from app.tasks.constants import (
    PROCESS_KNOWLEDGE_DOCUMENT_TASK,
)


logger = logging.getLogger(__name__)


@celery_app.task(
    bind=True,
    name=PROCESS_KNOWLEDGE_DOCUMENT_TASK,
    max_retries=settings.celery_task_max_retries,
    soft_time_limit=(
        settings.celery_task_soft_time_limit_seconds
    ),
    time_limit=settings.celery_task_time_limit_seconds,
)
def process_knowledge_document_task(
    self: Any,
    document_id: str,
) -> dict[str, Any]:
    """Chunk and embed one knowledge document in a worker."""

    try:
        parsed_document_id = UUID(
            document_id
        )

    except ValueError as exc:
        raise ValueError(
            "The knowledge document ID is invalid."
        ) from exc

    task_id = str(
        self.request.id
    )
    attempt_number = int(
        self.request.retries
    ) + 1

    try:
        return asyncio.run(
            _process_document(
                document_id=parsed_document_id,
                task_id=task_id,
                attempt_number=attempt_number,
            )
        )

    except KnowledgeDocumentNotFoundError:
        logger.warning(
            "Knowledge document %s no longer exists.",
            parsed_document_id,
        )

        return {
            "status": "ignored",
            "document_id": str(
                parsed_document_id
            ),
            "task_id": task_id,
        }

    except KnowledgeValidationError as exc:
        asyncio.run(
            _record_task_state(
                document_id=parsed_document_id,
                task_id=task_id,
                state="failed",
                error_message=str(exc),
                attempt_number=attempt_number,
            )
        )
        raise

    except SoftTimeLimitExceeded as exc:
        return _retry_or_fail(
            task=self,
            document_id=parsed_document_id,
            task_id=task_id,
            attempt_number=attempt_number,
            error=exc,
            error_message=(
                "Knowledge processing exceeded "
                "the worker soft time limit."
            ),
        )

    except (
        KnowledgeEmbeddingError,
        KnowledgeProcessingError,
    ) as exc:
        return _retry_or_fail(
            task=self,
            document_id=parsed_document_id,
            task_id=task_id,
            attempt_number=attempt_number,
            error=exc,
            error_message=str(exc),
        )

    except Exception as exc:
        logger.exception(
            "Unexpected background processing failure "
            "for knowledge document %s.",
            parsed_document_id,
        )

        return _retry_or_fail(
            task=self,
            document_id=parsed_document_id,
            task_id=task_id,
            attempt_number=attempt_number,
            error=exc,
            error_message=(
                "An unexpected background-processing "
                "error occurred."
            ),
        )


def _retry_or_fail(
    *,
    task: Any,
    document_id: UUID,
    task_id: str,
    attempt_number: int,
    error: Exception,
    error_message: str,
) -> Any:
    """Retry a transient failure or record terminal failure."""

    retries_used = int(
        task.request.retries
    )
    max_retries = (
        settings.celery_task_max_retries
    )

    if retries_used >= max_retries:
        asyncio.run(
            _record_task_state(
                document_id=document_id,
                task_id=task_id,
                state="failed",
                error_message=error_message,
                attempt_number=attempt_number,
            )
        )
        raise error

    countdown = min(
        settings.celery_task_retry_backoff_seconds
        * (2 ** retries_used),
        300,
    )

    asyncio.run(
        _record_task_state(
            document_id=document_id,
            task_id=task_id,
            state="retrying",
            error_message=error_message,
            attempt_number=attempt_number,
            retry_in_seconds=countdown,
        )
    )

    raise task.retry(
        exc=error,
        countdown=countdown,
    )


async def _process_document(
    *,
    document_id: UUID,
    task_id: str,
    attempt_number: int,
) -> dict[str, Any]:
    """Run one document-processing attempt."""

    engine = create_async_engine(
        settings.database_url,
        poolclass=NullPool,
        pool_pre_ping=True,
    )

    session_factory = async_sessionmaker(
        bind=engine,
        expire_on_commit=False,
        class_=AsyncSession,
    )

    try:
        async with session_factory() as session:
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

            document.document_metadata = {
                **document.document_metadata,
                "background_processing": {
                    "task_id": task_id,
                    "queue": settings.celery_knowledge_queue,
                    "state": "processing",
                    "attempt": attempt_number,
                    "started_at": datetime.now(
                        UTC
                    ).isoformat(),
                },
            }

            await session.commit()

            processed_document = (
                await knowledge_service.process_document(
                    session,
                    document_id=document_id,
                )
            )

            processed_document.document_metadata = {
                **processed_document.document_metadata,
                "background_processing": {
                    "task_id": task_id,
                    "queue": settings.celery_knowledge_queue,
                    "state": "completed",
                    "attempt": attempt_number,
                    "completed_at": datetime.now(
                        UTC
                    ).isoformat(),
                },
            }

            await session.commit()
            await session.refresh(
                processed_document
            )

            return {
                "status": "completed",
                "document_id": str(
                    processed_document.id
                ),
                "task_id": task_id,
                "chunk_count": (
                    processed_document.chunk_count
                ),
            }

    finally:
        await engine.dispose()


async def _record_task_state(
    *,
    document_id: UUID,
    task_id: str,
    state: str,
    error_message: str,
    attempt_number: int,
    retry_in_seconds: int | None = None,
) -> None:
    """Save worker retry or failure metadata."""

    engine = create_async_engine(
        settings.database_url,
        poolclass=NullPool,
        pool_pre_ping=True,
    )

    session_factory = async_sessionmaker(
        bind=engine,
        expire_on_commit=False,
        class_=AsyncSession,
    )

    try:
        async with session_factory() as session:
            document = (
                await knowledge_document_repository.get_by_id(
                    session,
                    document_id,
                )
            )

            if document is None:
                return

            metadata = {
                "task_id": task_id,
                "queue": settings.celery_knowledge_queue,
                "state": state,
                "attempt": attempt_number,
                "updated_at": datetime.now(
                    UTC
                ).isoformat(),
                "error": error_message[:2000],
            }

            if retry_in_seconds is not None:
                metadata["retry_in_seconds"] = (
                    retry_in_seconds
                )

            document.document_metadata = {
                **document.document_metadata,
                "background_processing": metadata,
            }

            await session.commit()

    finally:
        await engine.dispose()
