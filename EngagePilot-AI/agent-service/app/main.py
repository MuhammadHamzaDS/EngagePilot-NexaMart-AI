from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import settings
from app.db.session import engine


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Manage application startup and shutdown resources."""

    yield

    await engine.dispose()


def create_application() -> FastAPI:
    """Create and configure the EngagePilot application."""

    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "A general connector-based agent platform with "
            "capability routing, RAG, tools and approval workflows."
        ),
        debug=settings.debug,
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )

    cors_origins = list(
        dict.fromkeys(
            [
                *settings.cors_allowed_origins,
                *settings.widget_cors_allowed_origins,
            ]
        )
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=True,
        allow_methods=[
            "GET",
            "POST",
            "PUT",
            "PATCH",
            "DELETE",
            "OPTIONS",
        ],
        allow_headers=[
            "Accept",
            "Authorization",
            "Content-Type",
            "X-EngagePilot-Customer-Token",
            "X-EngagePilot-Connection-ID",
        ],
    )

    application.include_router(
        api_router,
        prefix=settings.api_v1_prefix,
    )

    return application


app = create_application()
