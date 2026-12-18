from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    status,
)
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import CurrentUser
from app.api.dependencies.platform_admin import require_platform_admin
from app.db.session import get_database_session
from app.schemas.connector_definition import (
    ConnectorDefinitionCreate,
    ConnectorDefinitionListResponse,
    ConnectorDefinitionRead,
    ConnectorDefinitionUpdate,
)
from app.services.connector_definition import (
    ConnectorDefinitionConflictError,
    ConnectorDefinitionNotFoundError,
    connector_definition_service,
)


router = APIRouter(
    prefix="/connector-definitions",
    tags=["Connector Definitions"],
)


@router.post(
    "/",
    response_model=ConnectorDefinitionRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a connector definition",
)
async def create_connector_definition(
    current_user: CurrentUser,
    payload: ConnectorDefinitionCreate,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> ConnectorDefinitionRead:
    """Register a connector supported by EngagePilot."""

    require_platform_admin(current_user)

    try:
        connector = await connector_definition_service.create(
            session,
            payload,
        )

    except ConnectorDefinitionConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    return ConnectorDefinitionRead.model_validate(
        connector
    )


@router.get(
    "/",
    response_model=ConnectorDefinitionListResponse,
    summary="List connector definitions",
)
async def list_connector_definitions(
    limit: int = Query(
        default=20,
        ge=1,
        le=100,
    ),
    offset: int = Query(
        default=0,
        ge=0,
    ),
    active_only: bool = Query(default=True),
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> ConnectorDefinitionListResponse:
    """Return supported connector definitions."""

    return await connector_definition_service.list(
        session,
        limit=limit,
        offset=offset,
        active_only=active_only,
    )


@router.get(
    "/{connector_id}/",
    response_model=ConnectorDefinitionRead,
    summary="Get a connector definition",
)
async def get_connector_definition(
    connector_id: UUID,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> ConnectorDefinitionRead:
    """Return one connector definition."""

    try:
        connector = await connector_definition_service.get(
            session,
            connector_id,
        )

    except ConnectorDefinitionNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return ConnectorDefinitionRead.model_validate(
        connector
    )


@router.patch(
    "/{connector_id}/",
    response_model=ConnectorDefinitionRead,
    summary="Update a connector definition",
)
async def update_connector_definition(
    current_user: CurrentUser,
    connector_id: UUID,
    payload: ConnectorDefinitionUpdate,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> ConnectorDefinitionRead:
    """Partially update a connector definition."""

    require_platform_admin(current_user)

    try:
        connector = await connector_definition_service.update(
            session,
            connector_id,
            payload,
        )

    except ConnectorDefinitionNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return ConnectorDefinitionRead.model_validate(
        connector
    )