from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Response,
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
from app.schemas.connection_credential import (
    ConnectionCredentialRead,
    ConnectionCredentialUpsert,
)
from app.services.connection_credential import (
    ConnectionCredentialConflictError,
    ConnectionCredentialNotFoundError,
    ConnectionCredentialValidationError,
    ConnectionNotFoundForCredentialError,
    connection_credential_service,
)


router = APIRouter(
    prefix="/connections",
    tags=["Connection Credentials"],
)


@router.put(
    "/{connection_id}/credentials/",
    response_model=ConnectionCredentialRead,
    status_code=status.HTTP_200_OK,
    summary="Save connection credentials",
)
async def upsert_connection_credentials(
    connection_id: UUID,
    payload: ConnectionCredentialUpsert,
    current_user: CurrentUser,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> ConnectionCredentialRead:
    """Securely create or replace connection credentials."""

    await require_connection_roles(
        session,
        connection_id=connection_id,
        current_user=current_user,
        roles=ORGANIZATION_MANAGE_ROLES,
    )

    try:
        credential = await connection_credential_service.upsert(
            session,
            connection_id=connection_id,
            payload=payload,
        )

    except ConnectionNotFoundForCredentialError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except ConnectionCredentialValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    except ConnectionCredentialConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    return ConnectionCredentialRead.model_validate(
        credential
    )


@router.get(
    "/{connection_id}/credentials/",
    response_model=ConnectionCredentialRead,
    summary="Get credential metadata",
)
async def get_connection_credential_metadata(
    connection_id: UUID,
    current_user: CurrentUser,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> ConnectionCredentialRead:
    """Return credential metadata without exposing secrets."""

    await require_connection_roles(
        session,
        connection_id=connection_id,
        current_user=current_user,
        roles=ORGANIZATION_READ_ROLES,
    )

    try:
        credential = (
            await connection_credential_service.get_metadata(
                session,
                connection_id=connection_id,
            )
        )

    except ConnectionNotFoundForCredentialError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except ConnectionCredentialNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return ConnectionCredentialRead.model_validate(
        credential
    )


@router.delete(
    "/{connection_id}/credentials/",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Disable connection credentials",
)
async def disable_connection_credentials(
    connection_id: UUID,
    current_user: CurrentUser,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> Response:
    """Disable credentials without exposing or deleting them."""

    await require_connection_roles(
        session,
        connection_id=connection_id,
        current_user=current_user,
        roles=ORGANIZATION_MANAGE_ROLES,
    )

    try:
        await connection_credential_service.disable(
            session,
            connection_id=connection_id,
        )

    except ConnectionNotFoundForCredentialError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except ConnectionCredentialNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return Response(
        status_code=status.HTTP_204_NO_CONTENT
    )
