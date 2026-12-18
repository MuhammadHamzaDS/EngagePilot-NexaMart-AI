from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    Response,
    status,
)
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import CurrentUser
from app.db.session import get_database_session
from app.repositories.organization_membership import (
    organization_membership_repository,
)
from app.schemas.auth import (
    AuthSessionResponse,
    CurrentUserResponse,
    LoginRequest,
    LogoutRequest,
    RefreshAccessTokenRequest,
    RegisterRequest,
)
from app.schemas.organization_membership import (
    OrganizationMembershipSummary,
)
from app.schemas.user import UserRead
from app.services.auth import (
    EmailAlreadyRegisteredError,
    InactiveUserError,
    InvalidCredentialsError,
    InvalidRefreshTokenError,
    RegistrationOrganizationConflictError,
    auth_service,
)


router = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
)


def _client_ip(request: Request) -> str | None:
    """Return the direct client address when available."""

    if request.client is None:
        return None

    return request.client.host


def _session_response(
    result: object,
) -> AuthSessionResponse:
    """Convert an AuthServiceResult to the API schema."""

    return AuthSessionResponse(
        user=UserRead.model_validate(result.user),
        memberships=[
            OrganizationMembershipSummary.model_validate(
                membership
            )
            for membership in result.memberships
        ],
        tokens=result.tokens,
    )


@router.post(
    "/register/",
    response_model=AuthSessionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register an organization owner",
)
async def register(
    payload: RegisterRequest,
    request: Request,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> AuthSessionResponse:
    """Register a user, organization and owner membership."""

    try:
        result = await auth_service.register(
            session,
            payload=payload,
            user_agent=request.headers.get(
                "user-agent"
            ),
            ip_address=_client_ip(request),
        )

    except EmailAlreadyRegisteredError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    except RegistrationOrganizationConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    return _session_response(result)


@router.post(
    "/login/",
    response_model=AuthSessionResponse,
    summary="Log in",
)
async def login(
    payload: LoginRequest,
    request: Request,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> AuthSessionResponse:
    """Authenticate a user and create a session."""

    try:
        result = await auth_service.login(
            session,
            payload=payload,
            user_agent=request.headers.get(
                "user-agent"
            ),
            ip_address=_client_ip(request),
        )

    except InvalidCredentialsError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
            headers={
                "WWW-Authenticate": "Bearer",
            },
        ) from exc

    except InactiveUserError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc

    return _session_response(result)


@router.post(
    "/refresh/",
    response_model=AuthSessionResponse,
    summary="Refresh an authenticated session",
)
async def refresh_access_token(
    payload: RefreshAccessTokenRequest,
    request: Request,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> AuthSessionResponse:
    """Rotate a refresh token and issue a new token pair."""

    try:
        result = await auth_service.refresh(
            session,
            raw_refresh_token=payload.refresh_token,
            user_agent=request.headers.get(
                "user-agent"
            ),
            ip_address=_client_ip(request),
        )

    except InvalidRefreshTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
            headers={
                "WWW-Authenticate": "Bearer",
            },
        ) from exc

    return _session_response(result)


@router.post(
    "/logout/",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Log out",
)
async def logout(
    payload: LogoutRequest,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> Response:
    """Revoke a refresh token."""

    await auth_service.logout(
        session,
        raw_refresh_token=payload.refresh_token,
    )

    return Response(
        status_code=status.HTTP_204_NO_CONTENT
    )


@router.get(
    "/me/",
    response_model=CurrentUserResponse,
    summary="Get the current user",
)
async def get_current_user_profile(
    current_user: CurrentUser,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> CurrentUserResponse:
    """Return the authenticated user and active memberships."""

    memberships = (
        await organization_membership_repository
        .list_active_by_user(
            session,
            user_id=current_user.id,
        )
    )

    return CurrentUserResponse(
        user=UserRead.model_validate(
            current_user
        ),
        memberships=[
            OrganizationMembershipSummary.model_validate(
                membership
            )
            for membership in memberships
        ],
    )
