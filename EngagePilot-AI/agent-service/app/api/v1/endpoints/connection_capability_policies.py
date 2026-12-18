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
from app.api.dependencies.organization_access import (
    ORGANIZATION_MANAGE_ROLES,
    ORGANIZATION_READ_ROLES,
    require_connection_roles,
)
from app.db.session import get_database_session
from app.schemas.connection_capability_policy import (
    ConnectionCapabilityPolicyListResponse,
    ConnectionCapabilityPolicyRead,
    ConnectionCapabilityPolicyUpdate,
    ConnectionCapabilitySyncResponse,
)
from app.services.connection_capability_policy import (
    CapabilityNotSupportedByConnectionError,
    ConnectionCapabilityPolicyConflictError,
    ConnectionCapabilityPolicyValidationError,
    ConnectionNotFoundForPolicyError,
    connection_capability_policy_service,
)


router = APIRouter(
    prefix="/connections",
    tags=["Connection Capability Policies"],
)


@router.post(
    "/{connection_id}/capabilities/sync/",
    response_model=ConnectionCapabilitySyncResponse,
    status_code=status.HTTP_200_OK,
    summary="Synchronize connection capability policies",
)
async def synchronize_connection_capabilities(
    connection_id: UUID,
    current_user: CurrentUser,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> ConnectionCapabilitySyncResponse:
    """Create safe policies for capabilities supported by the connector."""

    await require_connection_roles(
        session,
        connection_id=connection_id,
        current_user=current_user,
        roles=ORGANIZATION_MANAGE_ROLES,
    )

    try:
        return await connection_capability_policy_service.synchronize(
            session,
            connection_id=connection_id,
        )

    except ConnectionNotFoundForPolicyError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except ConnectionCapabilityPolicyConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc


@router.get(
    "/{connection_id}/capabilities/",
    response_model=ConnectionCapabilityPolicyListResponse,
    summary="List connection capability policies",
)
async def list_connection_capability_policies(
    connection_id: UUID,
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
    enabled_only: bool = Query(default=False),
    module_key: str | None = Query(
        default=None,
        min_length=2,
        max_length=100,
    ),
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> ConnectionCapabilityPolicyListResponse:
    """Return capability permissions for a connected system."""

    await require_connection_roles(
        session,
        connection_id=connection_id,
        current_user=current_user,
        roles=ORGANIZATION_READ_ROLES,
    )

    try:
        return await connection_capability_policy_service.list_for_connection(
            session,
            connection_id=connection_id,
            limit=limit,
            offset=offset,
            enabled_only=enabled_only,
            module_key=module_key,
        )

    except ConnectionNotFoundForPolicyError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.patch(
    "/{connection_id}/capabilities/{capability_id}/",
    response_model=ConnectionCapabilityPolicyRead,
    summary="Update a connection capability policy",
)
async def update_connection_capability_policy(
    connection_id: UUID,
    capability_id: UUID,
    payload: ConnectionCapabilityPolicyUpdate,
    current_user: CurrentUser,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> ConnectionCapabilityPolicyRead:
    """Enable, disable or configure a capability."""

    await require_connection_roles(
        session,
        connection_id=connection_id,
        current_user=current_user,
        roles=ORGANIZATION_MANAGE_ROLES,
    )

    try:
        policy = await connection_capability_policy_service.update(
            session,
            connection_id=connection_id,
            capability_id=capability_id,
            payload=payload,
        )

    except ConnectionNotFoundForPolicyError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except CapabilityNotSupportedByConnectionError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except ConnectionCapabilityPolicyValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    except ConnectionCapabilityPolicyConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    return ConnectionCapabilityPolicyRead.model_validate(
        policy
    )
