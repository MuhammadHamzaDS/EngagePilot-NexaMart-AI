from typing import Annotated
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    status,
)
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import CurrentUser
from app.api.dependencies.organization_access import (
    ORGANIZATION_MANAGE_ROLES,
    ORGANIZATION_READ_ROLES,
    require_connection_roles,
    require_organization_roles,
)
from app.db.session import get_database_session
from app.models.capability_definition import CapabilityDefinition
from app.models.capability_execution import CapabilityExecution
from app.models.connected_system import ConnectedSystem
from app.schemas.capability_execution import (
    CapabilityExecutionCancel,
    CapabilityExecutionPrepare,
    CapabilityExecutionRead,
    PendingCapabilityExecutionRead,
)
from app.services.capability_execution import (
    CapabilityExecutionCapabilityNotFoundError,
    CapabilityExecutionConflictError,
    CapabilityExecutionConnectionNotFoundError,
    CapabilityExecutionNotFoundError,
    CapabilityExecutionValidationError,
    capability_execution_service,
)


router = APIRouter(
    prefix="/capability-executions",
    tags=["Capability Executions"],
)


@router.post(
    "/prepare/",
    response_model=CapabilityExecutionRead,
    status_code=status.HTTP_201_CREATED,
    summary="Prepare a capability execution",
)
async def prepare_capability_execution(
    payload: CapabilityExecutionPrepare,
    current_user: CurrentUser,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> CapabilityExecutionRead:
    """Prepare an owner/admin initiated capability execution."""

    await require_connection_roles(
        session,
        connection_id=payload.connection_id,
        current_user=current_user,
        roles=ORGANIZATION_MANAGE_ROLES,
    )

    trusted_payload = payload.model_copy(
        update={
            "requested_by_type": "owner",
            "requested_by_id": str(current_user.id),
        }
    )

    try:
        execution = await capability_execution_service.prepare(
            session,
            trusted_payload,
        )

    except CapabilityExecutionConnectionNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except CapabilityExecutionCapabilityNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except CapabilityExecutionConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    except CapabilityExecutionValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    return CapabilityExecutionRead.model_validate(
        execution
    )


@router.get(
    "/pending/",
    response_model=list[PendingCapabilityExecutionRead],
    summary="List pending owner capability executions",
)
async def list_pending_owner_capability_executions(
    organization_id: UUID,
    current_user: CurrentUser,
    connection_id: UUID | None = None,
    limit: Annotated[
        int,
        Query(ge=1, le=100),
    ] = 100,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> list[PendingCapabilityExecutionRead]:
    """Return owner-approval actions that still require attention."""

    await require_organization_roles(
        session,
        organization_id=organization_id,
        current_user=current_user,
        roles=ORGANIZATION_MANAGE_ROLES,
    )

    statement = (
        select(
            CapabilityExecution,
            ConnectedSystem.name,
            CapabilityDefinition.key,
            CapabilityDefinition.name,
        )
        .join(
            ConnectedSystem,
            ConnectedSystem.id
            == CapabilityExecution.connected_system_id,
        )
        .join(
            CapabilityDefinition,
            CapabilityDefinition.id
            == CapabilityExecution.capability_definition_id,
        )
        .where(
            CapabilityExecution.organization_id
            == organization_id,
            CapabilityExecution.execution_mode
            == "owner_approval",
            CapabilityExecution.status.in_(
                {
                    "awaiting_owner_approval",
                    "ready",
                }
            ),
        )
        .order_by(
            CapabilityExecution.created_at.desc(),
            CapabilityExecution.id.desc(),
        )
        .limit(limit)
    )

    if connection_id is not None:
        statement = statement.where(
            CapabilityExecution.connected_system_id
            == connection_id
        )

    result = await session.execute(statement)

    items: list[PendingCapabilityExecutionRead] = []

    for (
        execution,
        connection_name,
        capability_key,
        capability_name,
    ) in result.all():
        base_payload = CapabilityExecutionRead.model_validate(
            execution
        ).model_dump()

        items.append(
            PendingCapabilityExecutionRead(
                **base_payload,
                connection_name=connection_name,
                capability_key=capability_key,
                capability_name=capability_name,
            )
        )

    return items


@router.get(
    "/{execution_id}/",
    response_model=CapabilityExecutionRead,
    summary="Get a capability execution",
)
async def get_capability_execution(
    execution_id: UUID,
    current_user: CurrentUser,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> CapabilityExecutionRead:
    """Return one capability execution record."""

    try:
        execution = await _get_authorized_execution(
            session,
            execution_id=execution_id,
            current_user=current_user,
            roles=ORGANIZATION_READ_ROLES,
        )

    except CapabilityExecutionNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return CapabilityExecutionRead.model_validate(
        execution
    )


@router.post(
    "/{execution_id}/confirm/",
    response_model=CapabilityExecutionRead,
    summary="Confirm a capability execution",
)
async def confirm_capability_execution(
    execution_id: UUID,
    current_user: CurrentUser,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> CapabilityExecutionRead:
    """Record customer confirmation."""

    try:
        await _get_authorized_execution(
            session,
            execution_id=execution_id,
            current_user=current_user,
            roles=ORGANIZATION_MANAGE_ROLES,
        )

        execution = await capability_execution_service.confirm(
            session,
            execution_id,
        )

    except CapabilityExecutionNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except CapabilityExecutionConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    return CapabilityExecutionRead.model_validate(
        execution
    )


@router.post(
    "/{execution_id}/approve/",
    response_model=CapabilityExecutionRead,
    summary="Approve a capability execution",
)
async def approve_capability_execution(
    execution_id: UUID,
    current_user: CurrentUser,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> CapabilityExecutionRead:
    """Record organization owner approval."""

    try:
        await _get_authorized_execution(
            session,
            execution_id=execution_id,
            current_user=current_user,
            roles=ORGANIZATION_MANAGE_ROLES,
        )

        execution = await capability_execution_service.approve(
            session,
            execution_id,
        )

    except CapabilityExecutionNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except CapabilityExecutionConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    return CapabilityExecutionRead.model_validate(
        execution
    )


@router.post(
    "/{execution_id}/cancel/",
    response_model=CapabilityExecutionRead,
    summary="Cancel a capability execution",
)
async def cancel_capability_execution(
    execution_id: UUID,
    payload: CapabilityExecutionCancel,
    current_user: CurrentUser,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> CapabilityExecutionRead:
    """Cancel a non-terminal execution."""

    try:
        await _get_authorized_execution(
            session,
            execution_id=execution_id,
            current_user=current_user,
            roles=ORGANIZATION_MANAGE_ROLES,
        )

        execution = await capability_execution_service.cancel(
            session,
            execution_id,
            payload,
        )

    except CapabilityExecutionNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except CapabilityExecutionConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    return CapabilityExecutionRead.model_validate(
        execution
    )


@router.post(
    "/{execution_id}/execute/",
    response_model=CapabilityExecutionRead,
    summary="Execute a ready capability",
)
async def execute_capability(
    execution_id: UUID,
    current_user: CurrentUser,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> CapabilityExecutionRead:
    """Execute a ready capability through its registered handler."""

    try:
        await _get_authorized_execution(
            session,
            execution_id=execution_id,
            current_user=current_user,
            roles=ORGANIZATION_MANAGE_ROLES,
        )

        execution = await capability_execution_service.execute(
            session,
            execution_id,
        )

    except CapabilityExecutionNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except CapabilityExecutionConnectionNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except CapabilityExecutionCapabilityNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except CapabilityExecutionConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    except CapabilityExecutionValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    return CapabilityExecutionRead.model_validate(
        execution
    )


async def _get_authorized_execution(
    session: AsyncSession,
    *,
    execution_id: UUID,
    current_user: CurrentUser,
    roles: set[str],
):
    """Return an execution after enforcing its organization access."""

    execution = await capability_execution_service.get(
        session,
        execution_id,
    )

    await require_organization_roles(
        session,
        organization_id=execution.organization_id,
        current_user=current_user,
        roles=roles,
    )

    return execution
