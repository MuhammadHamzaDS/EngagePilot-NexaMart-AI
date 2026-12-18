from typing import Literal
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
from app.schemas.capability_definition import (
    CapabilityDefinitionCreate,
    CapabilityDefinitionListResponse,
    CapabilityDefinitionRead,
    CapabilityDefinitionUpdate,
)
from app.services.capability_definition import (
    CapabilityDefinitionConflictError,
    CapabilityDefinitionNotFoundError,
    capability_definition_service,
)


router = APIRouter(
    prefix="/capability-definitions",
    tags=["Capability Definitions"],
)


@router.post(
    "/",
    response_model=CapabilityDefinitionRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a capability definition",
)
async def create_capability_definition(
    current_user: CurrentUser,
    payload: CapabilityDefinitionCreate,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> CapabilityDefinitionRead:
    """Register a general capability for the agent platform."""

    require_platform_admin(current_user)

    try:
        capability = await capability_definition_service.create(
            session,
            payload,
        )

    except CapabilityDefinitionConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    return CapabilityDefinitionRead.model_validate(
        capability
    )


@router.get(
    "/",
    response_model=CapabilityDefinitionListResponse,
    summary="List capability definitions",
)
async def list_capability_definitions(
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
    action_type: Literal[
        "read",
        "write",
    ] | None = Query(default=None),
    risk_level: Literal[
        "low",
        "medium",
        "high",
        "critical",
    ] | None = Query(default=None),
    search: str | None = Query(
        default=None,
        min_length=1,
        max_length=160,
    ),
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> CapabilityDefinitionListResponse:
    """Return filtered and paginated capability definitions."""

    return await capability_definition_service.list(
        session,
        limit=limit,
        offset=offset,
        active_only=active_only,
        module_key=module_key,
        action_type=action_type,
        risk_level=risk_level,
        search=search,
    )


@router.get(
    "/{capability_id}/",
    response_model=CapabilityDefinitionRead,
    summary="Get a capability definition",
)
async def get_capability_definition(
    capability_id: UUID,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> CapabilityDefinitionRead:
    """Return one capability definition."""

    try:
        capability = await capability_definition_service.get(
            session,
            capability_id,
        )

    except CapabilityDefinitionNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return CapabilityDefinitionRead.model_validate(
        capability
    )


@router.patch(
    "/{capability_id}/",
    response_model=CapabilityDefinitionRead,
    summary="Update a capability definition",
)
async def update_capability_definition(
    current_user: CurrentUser,
    capability_id: UUID,
    payload: CapabilityDefinitionUpdate,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> CapabilityDefinitionRead:
    """Partially update a capability definition."""

    require_platform_admin(current_user)

    try:
        capability = await capability_definition_service.update(
            session,
            capability_id,
            payload,
        )

    except CapabilityDefinitionNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except CapabilityDefinitionConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    return CapabilityDefinitionRead.model_validate(
        capability
    )