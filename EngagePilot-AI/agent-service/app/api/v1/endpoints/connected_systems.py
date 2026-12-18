from typing import Literal
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Response,
    status,
)
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import CurrentUser
from app.api.dependencies.organization_access import (
    ORGANIZATION_MANAGE_ROLES,
    ORGANIZATION_READ_ROLES,
    require_connection_roles,
    require_organization_roles,
)
from app.db.session import get_database_session
from app.schemas.connected_system import (
    ConnectedSystemCreate,
    ConnectedSystemListResponse,
    ConnectedSystemRead,
    ConnectedSystemUpdate,
)
from app.services.connected_system import (
    ConnectedSystemConflictError,
    ConnectedSystemNotFoundError,
    ConnectedSystemValidationError,
    ConnectorNotFoundForConnectionError,
    OrganizationNotFoundForConnectionError,
    connected_system_service,
)


router = APIRouter(
    tags=["Connected Systems"],
)


@router.post(
    "/organizations/{organization_id}/connections/",
    response_model=ConnectedSystemRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a connected system",
)
async def create_connected_system(
    organization_id: UUID,
    payload: ConnectedSystemCreate,
    current_user: CurrentUser,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> ConnectedSystemRead:
    """Connect an external system to an organization."""

    await require_organization_roles(
        session,
        organization_id=organization_id,
        current_user=current_user,
        roles=ORGANIZATION_MANAGE_ROLES,
    )

    try:
        connected_system = await connected_system_service.create(
            session,
            organization_id=organization_id,
            payload=payload,
        )

    except OrganizationNotFoundForConnectionError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except ConnectorNotFoundForConnectionError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except ConnectedSystemConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    except ConnectedSystemValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    return ConnectedSystemRead.model_validate(
        connected_system
    )


@router.get(
    "/organizations/{organization_id}/connections/",
    response_model=ConnectedSystemListResponse,
    summary="List organization connections",
)
async def list_connected_systems(
    organization_id: UUID,
    current_user: CurrentUser,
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
    connection_status: Literal[
        "pending",
        "connected",
        "error",
        "disabled",
    ] | None = Query(
        default=None,
        alias="status",
    ),
    connector_definition_id: UUID | None = Query(
        default=None,
    ),
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> ConnectedSystemListResponse:
    """Return systems connected to an organization."""

    await require_organization_roles(
        session,
        organization_id=organization_id,
        current_user=current_user,
        roles=ORGANIZATION_READ_ROLES,
    )

    try:
        return await connected_system_service.list_for_organization(
            session,
            organization_id=organization_id,
            limit=limit,
            offset=offset,
            active_only=active_only,
            status=connection_status,
            connector_definition_id=(
                connector_definition_id
            ),
        )

    except OrganizationNotFoundForConnectionError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.get(
    "/connections/{connection_id}/",
    response_model=ConnectedSystemRead,
    summary="Get a connected system",
)
async def get_connected_system(
    connection_id: UUID,
    current_user: CurrentUser,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> ConnectedSystemRead:
    """Return one connected system."""

    await require_connection_roles(
        session,
        connection_id=connection_id,
        current_user=current_user,
        roles=ORGANIZATION_READ_ROLES,
    )

    try:
        connected_system = await connected_system_service.get(
            session,
            connection_id,
        )

    except ConnectedSystemNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return ConnectedSystemRead.model_validate(
        connected_system
    )


@router.patch(
    "/connections/{connection_id}/",
    response_model=ConnectedSystemRead,
    summary="Update a connected system",
)
async def update_connected_system(
    connection_id: UUID,
    payload: ConnectedSystemUpdate,
    current_user: CurrentUser,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> ConnectedSystemRead:
    """Update connected-system configuration."""

    await require_connection_roles(
        session,
        connection_id=connection_id,
        current_user=current_user,
        roles=ORGANIZATION_MANAGE_ROLES,
    )

    try:
        connected_system = await connected_system_service.update(
            session,
            connection_id=connection_id,
            payload=payload,
        )

    except ConnectedSystemNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except ConnectedSystemConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    return ConnectedSystemRead.model_validate(
        connected_system
    )


@router.delete(
    "/connections/{connection_id}/",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Disconnect a connected system",
)
async def disconnect_connected_system(
    connection_id: UUID,
    current_user: CurrentUser,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> Response:
    """Disable a connected system without deleting its history."""

    await require_connection_roles(
        session,
        connection_id=connection_id,
        current_user=current_user,
        roles=ORGANIZATION_MANAGE_ROLES,
    )

    try:
        await connected_system_service.disconnect(
            session,
            connection_id,
        )

    except ConnectedSystemNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return Response(
        status_code=status.HTTP_204_NO_CONTENT
    )
