from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status,
)
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import CurrentUser
from app.api.dependencies.organization_access import (
    ORGANIZATION_MANAGE_ROLES,
    require_connection_roles,
)
from app.db.session import get_database_session
from app.schemas.connection_verification import (
    ConnectionVerificationResponse,
)
from app.services.connection_verification import (
    ConnectionNotFoundForVerificationError,
    ConnectionVerificationValidationError,
    ConnectorNotFoundForVerificationError,
    connection_verification_service,
)


router = APIRouter(
    prefix="/connections",
    tags=["Connection Verification"],
)


@router.post(
    "/{connection_id}/verify/",
    response_model=ConnectionVerificationResponse,
    status_code=status.HTTP_200_OK,
    summary="Verify a connected system",
)
async def verify_connected_system(
    connection_id: UUID,
    current_user: CurrentUser,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> ConnectionVerificationResponse:
    """Verify credentials and remote-system connectivity."""

    await require_connection_roles(
        session,
        connection_id=connection_id,
        current_user=current_user,
        roles=ORGANIZATION_MANAGE_ROLES,
    )

    try:
        return await connection_verification_service.verify(
            session,
            connection_id=connection_id,
        )

    except ConnectionNotFoundForVerificationError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except ConnectorNotFoundForVerificationError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except ConnectionVerificationValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
