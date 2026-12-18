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
    require_organization_roles,
)
from app.db.session import get_database_session
from app.schemas.organization import (
    OrganizationCreate,
    OrganizationListResponse,
    OrganizationRead,
    OrganizationUpdate,
)
from app.services.organization import (
    OrganizationNotFoundError,
    OrganizationSlugConflictError,
    organization_service,
)


router = APIRouter(
    prefix="/organizations",
    tags=["Organizations"],
)


@router.post(
    "/",
    response_model=OrganizationRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create an organization",
)
async def create_organization(
    payload: OrganizationCreate,
    current_user: CurrentUser,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> OrganizationRead:
    """Create a new organization."""

    try:
        organization = await organization_service.create(
            session,
            payload,
            owner_user_id=current_user.id,
        )

    except OrganizationSlugConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    return OrganizationRead.model_validate(
        organization
    )


@router.get(
    "/",
    response_model=OrganizationListResponse,
    summary="List organizations",
)
async def list_organizations(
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
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> OrganizationListResponse:
    """Return a paginated organization list."""

    return await organization_service.list(
        session,
        limit=limit,
        offset=offset,
        user_id=None if current_user.is_platform_admin else current_user.id,
    )


@router.get(
    "/{organization_id}/",
    response_model=OrganizationRead,
    summary="Get an organization",
)
async def get_organization(
    organization_id: UUID,
    current_user: CurrentUser,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> OrganizationRead:
    """Return a single organization after access validation."""

    await require_organization_roles(
        session, organization_id=organization_id,
        current_user=current_user, roles=ORGANIZATION_READ_ROLES,
    )

    try:
        organization = await organization_service.get(
            session,
            organization_id,
        )

    except OrganizationNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return OrganizationRead.model_validate(
        organization
    )


@router.patch(
    "/{organization_id}/",
    response_model=OrganizationRead,
    summary="Update an organization",
)
async def update_organization(
    organization_id: UUID,
    payload: OrganizationUpdate,
    current_user: CurrentUser,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> OrganizationRead:
    """Partially update an organization after owner/admin authorization."""

    await require_organization_roles(
        session, organization_id=organization_id,
        current_user=current_user, roles=ORGANIZATION_MANAGE_ROLES,
    )

    try:
        organization = await organization_service.update(
            session,
            organization_id,
            payload,
        )

    except OrganizationNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except OrganizationSlugConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    return OrganizationRead.model_validate(
        organization
    )