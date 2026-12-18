from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import (
    HTTPAuthorizationCredentials,
    HTTPBearer,
)
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.exceptions import AuthenticationError
from app.auth.security import decode_access_token
from app.db.session import get_database_session
from app.models.user import User
from app.repositories.user import user_repository


bearer_scheme = HTTPBearer(
    auto_error=False,
)


async def get_current_user(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(bearer_scheme),
    ],
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> User:
    """Resolve the authenticated active user."""

    authentication_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication credentials are invalid.",
        headers={
            "WWW-Authenticate": "Bearer",
        },
    )

    if (
        credentials is None
        or credentials.scheme.lower() != "bearer"
    ):
        raise authentication_error

    try:
        user_id = decode_access_token(
            credentials.credentials
        )
    except AuthenticationError as exc:
        raise authentication_error from exc

    user = await user_repository.get_by_id(
        session,
        user_id,
    )

    if user is None:
        raise authentication_error

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This user account is disabled.",
        )

    return user


async def get_optional_current_user(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(bearer_scheme),
    ],
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> User | None:
    """Resolve an authenticated user when a bearer token is supplied."""

    if credentials is None:
        return None

    if credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials are invalid.",
            headers={
                "WWW-Authenticate": "Bearer",
            },
        )

    try:
        user_id = decode_access_token(
            credentials.credentials
        )
    except AuthenticationError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials are invalid.",
            headers={
                "WWW-Authenticate": "Bearer",
            },
        ) from exc

    user = await user_repository.get_by_id(
        session,
        user_id,
    )

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials are invalid.",
            headers={
                "WWW-Authenticate": "Bearer",
            },
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This user account is disabled.",
        )

    return user


CurrentUser = Annotated[
    User,
    Depends(get_current_user),
]


OptionalCurrentUser = Annotated[
    User | None,
    Depends(get_optional_current_user),
]