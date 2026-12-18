from collections.abc import Collection
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.connected_system import ConnectedSystem
from app.models.user import User
from app.repositories.connected_system import (
    connected_system_repository,
)
from app.services.organization_membership import (
    MembershipPermissionError,
    organization_membership_service,
)


ORGANIZATION_READ_ROLES = {
    "owner",
    "admin",
    "support_agent",
    "marketing_manager",
    "viewer",
}

ORGANIZATION_MANAGE_ROLES = {
    "owner",
    "admin",
}


async def require_organization_roles(
    session: AsyncSession,
    *,
    organization_id: UUID,
    current_user: User,
    roles: Collection[str],
) -> None:
    """Require an active organization role or platform-admin access."""

    if current_user.is_platform_admin:
        return

    try:
        await organization_membership_service.require_roles(
            session,
            organization_id=organization_id,
            user_id=current_user.id,
            roles=roles,
        )
    except MembershipPermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "You do not have permission to access "
                "this organization."
            ),
        ) from exc


async def require_connection_roles(
    session: AsyncSession,
    *,
    connection_id: UUID,
    current_user: User,
    roles: Collection[str],
) -> ConnectedSystem:
    """Require access to the organization owning a connection."""

    connection = await connected_system_repository.get_by_id(
        session,
        connection_id,
    )

    if connection is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Connected system was not found.",
        )

    await require_organization_roles(
        session,
        organization_id=connection.organization_id,
        current_user=current_user,
        roles=roles,
    )

    return connection
