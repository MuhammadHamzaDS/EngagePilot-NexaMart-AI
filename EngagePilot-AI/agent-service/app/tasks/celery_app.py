from celery import Celery

from app.core.config import settings
from app.tasks.constants import (
    PROCESS_KNOWLEDGE_DOCUMENT_TASK,
)


celery_app = Celery(
    "engagepilot",
    broker=settings.celery_broker_url,
    include=[
        "app.tasks.knowledge_tasks",
    ],
)

celery_app.conf.update(
    task_default_queue=settings.celery_default_queue,
    task_routes={
        PROCESS_KNOWLEDGE_DOCUMENT_TASK: {
            "queue": settings.celery_knowledge_queue,
        },
    },
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    task_ignore_result=True,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    broker_connection_retry_on_startup=True,
    broker_transport_options={
        "visibility_timeout": (
            settings.celery_visibility_timeout_seconds
        ),
    },
    enable_utc=True,
    timezone="UTC",
)
