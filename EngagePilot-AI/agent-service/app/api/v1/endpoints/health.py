from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.session import get_database_session


router = APIRouter(
    prefix="/system",
    tags=["System"],
)


class HealthResponse(BaseModel):
    """Application health response."""

    status: Literal["healthy"]
    service: str
    environment: str
    version: str
    timestamp: datetime


class ReadinessResponse(BaseModel):
    """Application readiness response."""

    status: Literal["ready"]
    database: Literal["connected"]
    timestamp: datetime


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Check service health",
)
async def health_check() -> HealthResponse:
    """Return the current service health status."""

    return HealthResponse(
        status="healthy",
        service=settings.app_name,
        environment=settings.app_env,
        version=settings.app_version,
        timestamp=datetime.now(UTC),
    )


@router.get(
    "/ready",
    response_model=ReadinessResponse,
    summary="Check service readiness",
)
async def readiness_check(
    session: AsyncSession = Depends(get_database_session),
) -> ReadinessResponse:
    """Verify that the service can connect to PostgreSQL."""

    try:
        await session.execute(text("SELECT 1"))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database connection is unavailable.",
        ) from exc

    return ReadinessResponse(
        status="ready",
        database="connected",
        timestamp=datetime.now(UTC),
    )