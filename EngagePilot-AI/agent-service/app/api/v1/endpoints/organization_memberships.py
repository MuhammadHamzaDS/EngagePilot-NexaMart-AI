from typing import Annotated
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
from app.db.session import get_database_session
from app.schemas.organization_membership import (
    OrganizationMembershipCreate,
    OrganizationMembershipRead,
    OrganizationMembershipUpdate,
)
from app.services.organization_membership import (
    LastOwnerError,
    MembershipConflictError,
    MembershipNotFoundError,
    MembershipOrganizationNotFoundError,
    MembershipPermissionError,
    MembershipUserNotFoundError,
    organization_membership_service,
)


router = APIRouter(
    tags=["Organization Members"],
)


def _raise_membership_http_error(
    exc: Exception,
) -> None:
    """Translate membership service errors to HTTP errors."""

    if isinstance(
        exc,
        (
            MembershipOrganizationNotFoundError,
            MembershipNotFoundError,
            MembershipUserNotFoundError,
        ),
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    if isinstance(
        exc,
        MembershipPermissionError,
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc

    if isinstance(
        exc,
        (
            MembershipConflictError,
            LastOwnerError,
        ),
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    raise exc


@router.get(
    "/organizations/{organization_id}/members/",
    response_model=list[OrganizationMembershipRead],
    summary="List organization members",
)
async def list_organization_members(
    organization_id: UUID,
    current_user: CurrentUser,
    offset: Annotated[
        int,
        Query(ge=0),
    ] = 0,
    limit: Annotated[
        int,
        Query(ge=1, le=200),
    ] = 100,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> list[OrganizationMembershipRead]:
    """Return organization team members."""

    try:
        memberships = (
            await organization_membership_service
            .list_members(
                session,
                organization_id=organization_id,
                actor_user_id=current_user.id,
                offset=offset,
                limit=limit,
            )
        )
    except Exception as exc:
        _raise_membership_http_error(exc)
        raise

    return [
        OrganizationMembershipRead.model_validate(
            membership
        )
        for membership in memberships
    ]


@router.post(
    "/organizations/{organization_id}/members/",
    response_model=OrganizationMembershipRead,
    status_code=status.HTTP_201_CREATED,
    summary="Add an organization member",
)
async def add_organization_member(
    organization_id: UUID,
    payload: OrganizationMembershipCreate,
    current_user: CurrentUser,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> OrganizationMembershipRead:
    """Add an existing registered user to an organization."""

    try:
        membership = (
            await organization_membership_service
            .add_member(
                session,
                organization_id=organization_id,
                actor_user_id=current_user.id,
                payload=payload,
            )
        )
    except Exception as exc:
        _raise_membership_http_error(exc)
        raise

    return OrganizationMembershipRead.model_validate(
        membership
    )


@router.patch(
    "/organizations/{organization_id}/members/{membership_id}/",
    response_model=OrganizationMembershipRead,
    summary="Update an organization member",
)
async def update_organization_member(
    organization_id: UUID,
    membership_id: UUID,
    payload: OrganizationMembershipUpdate,
    current_user: CurrentUser,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> OrganizationMembershipRead:
    """Update an organization member role or active state."""

    try:
        membership = (
            await organization_membership_service
            .update_member(
                session,
                organization_id=organization_id,
                membership_id=membership_id,
                actor_user_id=current_user.id,
                payload=payload,
            )
        )
    except Exception as exc:
        _raise_membership_http_error(exc)
        raise

    return OrganizationMembershipRead.model_validate(
        membership
    )


@router.delete(
    "/organizations/{organization_id}/members/{membership_id}/",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remove an organization member",
)
async def remove_organization_member(
    organization_id: UUID,
    membership_id: UUID,
    current_user: CurrentUser,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> Response:
    """Remove a user from an organization."""

    try:
        await organization_membership_service.delete_member(
            session,
            organization_id=organization_id,
            membership_id=membership_id,
            actor_user_id=current_user.id,
        )
    except Exception as exc:
        _raise_membership_http_error(exc)
        raise

    return Response(
        status_code=status.HTTP_204_NO_CONTENT
    )
