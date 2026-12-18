from typing import Literal

from pydantic import BaseModel

from app.schemas.knowledge import KnowledgeDocumentRead


class KnowledgeDocumentQueuedResponse(BaseModel):
    """Response returned after background work is queued."""

    task_id: str
    queue: str
    status: Literal["queued"]
    document: KnowledgeDocumentRead
