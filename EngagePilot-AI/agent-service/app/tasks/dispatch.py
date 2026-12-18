from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.knowledge_document import KnowledgeDocument
from app.tasks.celery_app import celery_app
from app.tasks.constants import (
    PROCESS_KNOWLEDGE_DOCUMENT_TASK,
)


class KnowledgeTaskValidationError(Exception):
    """Raised when a document cannot be queued."""


class KnowledgeTaskConflictError(Exception):
    """Raised when processing is already queued or running."""


class KnowledgeTaskDispatchError(Exception):
    """Raised when a task cannot be sent to Celery."""


async def enqueue_knowledge_document(
    session: AsyncSession,
    *,
    document: KnowledgeDocument,
) -> str:
    """Queue one knowledge document for background processing."""

    if document.status == "archived" or not document.is_active:
        raise KnowledgeTaskValidationError(
            "Archived knowledge documents cannot be processed."
        )

    background_metadata = _get_background_metadata(
        document.document_metadata
    )

    if document.status == "processing":
        raise KnowledgeTaskConflictError(
            "This knowledge document is already being processed."
        )

    if (
        document.status == "pending"
        and background_metadata.get("state") == "queued"
        and background_metadata.get("task_id")
    ):
        raise KnowledgeTaskConflictError(
            "Processing is already queued for this document."
        )

    task_id = str(
        uuid4()
    )
    queued_at = datetime.now(
        UTC
    )

    document.status = "pending"
    document.processing_error = None
    document.processed_at = None
    document.document_metadata = {
        **document.document_metadata,
        "background_processing": {
            "task_id": task_id,
            "queue": settings.celery_knowledge_queue,
            "state": "queued",
            "queued_at": queued_at.isoformat(),
        },
    }

    await session.commit()
    await session.refresh(
        document
    )

    try:
        celery_app.send_task(
            PROCESS_KNOWLEDGE_DOCUMENT_TASK,
            args=[
                str(document.id),
            ],
            task_id=task_id,
            queue=settings.celery_knowledge_queue,
        )

    except Exception as exc:
        await session.rollback()

        document.document_metadata = {
            **document.document_metadata,
            "background_processing": {
                "task_id": task_id,
                "queue": settings.celery_knowledge_queue,
                "state": "dispatch_failed",
                "queued_at": queued_at.isoformat(),
                "failed_at": datetime.now(
                    UTC
                ).isoformat(),
            },
        }

        await session.commit()
        await session.refresh(
            document
        )

        raise KnowledgeTaskDispatchError(
            "The knowledge-processing task could not "
            "be sent to the background worker."
        ) from exc

    return task_id


def _get_background_metadata(
    document_metadata: dict[str, Any],
) -> dict[str, Any]:
    """Return normalized background-processing metadata."""

    value = document_metadata.get(
        "background_processing"
    )

    if isinstance(value, dict):
        return value

    return {}
