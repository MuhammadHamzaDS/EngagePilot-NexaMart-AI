from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status,
)
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_database_session
from app.schemas.capability_access import (
    CapabilityAccessRequest,
    CapabilityAccessResponse,
)
from app.services.capability_access import (
    CapabilityNotFoundForAccessError,
    ConnectionNotFoundForAccessError,
    capability_access_service,
)


router = APIRouter(
    prefix="/capability-access",
    tags=["Capability Access"],
)


@router.post(
    "/evaluate/",
    response_model=CapabilityAccessResponse,
    status_code=status.HTTP_200_OK,
    summary="Evaluate capability access",
)
async def evaluate_capability_access(
    payload: CapabilityAccessRequest,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> CapabilityAccessResponse:
    """Evaluate whether a capability can currently execute."""

    try:
        return await capability_access_service.evaluate(
            session,
            payload,
        )

    except ConnectionNotFoundForAccessError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except CapabilityNotFoundForAccessError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc