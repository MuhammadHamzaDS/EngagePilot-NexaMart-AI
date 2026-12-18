from dataclasses import dataclass
from secrets import compare_digest
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Header, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_database_session
from app.services.connection_credential import (
    ConnectionCredentialNotFoundError,
    ConnectionCredentialUnavailableError,
    ConnectionNotFoundForCredentialError,
    connection_credential_service,
)


store_backend_bearer = HTTPBearer(
    auto_error=False,
)


@dataclass(frozen=True, slots=True)
class TrustedStoreBackend:
    """Verified store backend bound to one connected system."""

    connection_id: UUID
    organization_id: UUID


async def get_trusted_store_backend(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(store_backend_bearer),
    ],
    raw_connection_id: Annotated[
        str | None,
        Header(alias="X-EngagePilot-Connection-ID"),
    ] = None,
    session: AsyncSession = Depends(
        get_database_session
    ),
) -> TrustedStoreBackend:
    """Authenticate a store backend using its connection credential."""

    authentication_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Store backend authentication credentials are invalid.",
        headers={
            "WWW-Authenticate": "Bearer",
        },
    )

    if (
        credentials is None
        or credentials.scheme.casefold() != "bearer"
        or not credentials.credentials.strip()
    ):
        raise authentication_error

    try:
        connection_id = UUID(
            str(raw_connection_id or "").strip()
        )
    except ValueError as exc:
        raise authentication_error from exc

    try:
        connection = await connection_credential_service.get_connection(
            session,
            connection_id,
        )

        stored_credentials = (
            await connection_credential_service.get_decrypted_credentials(
                session,
                connection_id=connection_id,
            )
        )
    except ConnectionNotFoundForCredentialError as exc:
        raise authentication_error from exc
    except (
        ConnectionCredentialNotFoundError,
        ConnectionCredentialUnavailableError,
    ) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Customer session bootstrap is not configured "
                "for this connected system."
            ),
        ) from exc

    if not connection.is_active or connection.status != "connected":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "The connected system is not ready for customer "
                "session bootstrap."
            ),
        )

    expected_token = str(
        stored_credentials.get("customer_bootstrap_token")
        or stored_credentials.get("api_token")
        or ""
    ).strip()

    supplied_token = credentials.credentials.strip()

    if (
        not expected_token
        or not compare_digest(
            supplied_token,
            expected_token,
        )
    ):
        raise authentication_error

    return TrustedStoreBackend(
        connection_id=connection.id,
        organization_id=connection.organization_id,
    )


TrustedStoreBackendDependency = Annotated[
    TrustedStoreBackend,
    Depends(get_trusted_store_backend),
]
