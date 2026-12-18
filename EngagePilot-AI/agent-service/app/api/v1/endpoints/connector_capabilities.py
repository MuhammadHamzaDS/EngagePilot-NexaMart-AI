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
from app.api.dependencies.platform_admin import require_platform_admin
from app.db.session import get_database_session
from app.schemas.connector_capability import (
    ConnectorCapabilityCreate,
    ConnectorCapabilityListResponse,
    ConnectorCapabilityRead,
    ConnectorCapabilityUpdate,
)
from app.services.connector_capability import (
    CapabilityNotFoundForConnectorError,
    ConnectorCapabilityConflictError,
    ConnectorCapabilityNotFoundError,
    ConnectorCapabilityValidationError,
    ConnectorNotFoundForCapabilityError,
    connector_capability_service,
)


router = APIRouter(
    tags=["Connector Capabilities"],
)


@router.post(
    "/connector-definitions/{connector_definition_id}/capabilities/",
    response_model=ConnectorCapabilityRead,
    status_code=status.HTTP_201_CREATED,
    summary="Add a capability to a connector",
)
async def create_connector_capability(
    current_user: CurrentUser,
    connector_definition_id: UUID,
    payload: ConnectorCapabilityCreate,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> ConnectorCapabilityRead:
    """Map a general capability to a connector."""

    require_platform_admin(current_user)

    try:
        connector_capability = (
            await connector_capability_service.create(
                session,
                connector_definition_id=connector_definition_id,
                payload=payload,
            )
        )

    except ConnectorNotFoundForCapabilityError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except CapabilityNotFoundForConnectorError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except ConnectorCapabilityConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    except ConnectorCapabilityValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    return ConnectorCapabilityRead.model_validate(
        connector_capability
    )


@router.get(
    "/connector-definitions/{connector_definition_id}/capabilities/",
    response_model=ConnectorCapabilityListResponse,
    summary="List capabilities supported by a connector",
)
async def list_connector_capabilities(
    connector_definition_id: UUID,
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
    module_key: str | None = Query(
        default=None,
        min_length=2,
        max_length=100,
    ),
    search: str | None = Query(
        default=None,
        min_length=1,
        max_length=160,
    ),
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> ConnectorCapabilityListResponse:
    """Return capabilities supported by a connector."""

    try:
        return await connector_capability_service.list_for_connector(
            session,
            connector_definition_id=connector_definition_id,
            limit=limit,
            offset=offset,
            active_only=active_only,
            module_key=module_key,
            search=search,
        )

    except ConnectorNotFoundForCapabilityError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.get(
    "/connector-capabilities/{connector_capability_id}/",
    response_model=ConnectorCapabilityRead,
    summary="Get a connector capability",
)
async def get_connector_capability(
    connector_capability_id: UUID,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> ConnectorCapabilityRead:
    """Return one connector capability mapping."""

    try:
        connector_capability = (
            await connector_capability_service.get(
                session,
                connector_capability_id,
            )
        )

    except ConnectorCapabilityNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return ConnectorCapabilityRead.model_validate(
        connector_capability
    )


@router.patch(
    "/connector-capabilities/{connector_capability_id}/",
    response_model=ConnectorCapabilityRead,
    summary="Update a connector capability",
)
async def update_connector_capability(
    current_user: CurrentUser,
    connector_capability_id: UUID,
    payload: ConnectorCapabilityUpdate,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> ConnectorCapabilityRead:
    """Update a connector capability mapping."""

    require_platform_admin(current_user)

    try:
        connector_capability = (
            await connector_capability_service.update(
                session,
                connector_capability_id=connector_capability_id,
                payload=payload,
            )
        )

    except ConnectorCapabilityNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except ConnectorCapabilityConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    return ConnectorCapabilityRead.model_validate(
        connector_capability
    )


@router.delete(
    "/connector-capabilities/{connector_capability_id}/",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Disable a connector capability",
)
async def disable_connector_capability(
    current_user: CurrentUser,
    connector_capability_id: UUID,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> Response:
    """Disable a connector capability without deleting history."""

    require_platform_admin(current_user)

    try:
        await connector_capability_service.disable(
            session,
            connector_capability_id,
        )

    except ConnectorCapabilityNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return Response(
        status_code=status.HTTP_204_NO_CONTENT
    )