from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import jwt

from app.auth.exceptions import (
    AuthenticationConfigurationError,
    AuthenticationError,
)
from app.core.config import settings


CUSTOMER_SESSION_AUDIENCE = "engagepilot-customer-widget"
CUSTOMER_SESSION_EXPIRE_MINUTES = 30


@dataclass(frozen=True, slots=True)
class CustomerSessionClaims:
    """Trusted customer identity bound to one conversation."""

    external_customer_id: str
    conversation_id: UUID
    organization_id: UUID
    connected_system_id: UUID
    expires_at: datetime


def _get_signing_secret() -> str:
    """Return the configured JWT signing key."""

    secret = settings.jwt_secret_key.get_secret_value()

    if len(secret) < 32:
        raise AuthenticationConfigurationError(
            "JWT_SECRET_KEY must contain at least 32 characters."
        )

    return secret


def create_customer_session_token(
    *,
    external_customer_id: str,
    conversation_id: UUID,
    organization_id: UUID,
    connected_system_id: UUID,
) -> tuple[str, datetime]:
    """Create a short-lived signed customer conversation token."""

    normalized_customer_id = str(external_customer_id).strip()

    if not normalized_customer_id:
        raise AuthenticationError(
            "A verified external customer ID is required."
        )

    issued_at = datetime.now(UTC)
    expires_at = issued_at + timedelta(
        minutes=CUSTOMER_SESSION_EXPIRE_MINUTES
    )

    payload: dict[str, Any] = {
        "sub": normalized_customer_id,
        "type": "customer_session",
        "conversation_id": str(conversation_id),
        "organization_id": str(organization_id),
        "connected_system_id": str(connected_system_id),
        "jti": str(uuid4()),
        "iat": issued_at,
        "nbf": issued_at,
        "exp": expires_at,
        "iss": settings.jwt_issuer,
        "aud": CUSTOMER_SESSION_AUDIENCE,
    }

    token = jwt.encode(
        payload,
        _get_signing_secret(),
        algorithm=settings.jwt_algorithm,
    )

    return token, expires_at


def decode_customer_session_token(
    token: str,
) -> CustomerSessionClaims:
    """Validate a signed customer session token."""

    try:
        payload = jwt.decode(
            token,
            _get_signing_secret(),
            algorithms=[settings.jwt_algorithm],
            issuer=settings.jwt_issuer,
            audience=CUSTOMER_SESSION_AUDIENCE,
            options={
                "require": [
                    "sub",
                    "type",
                    "conversation_id",
                    "organization_id",
                    "connected_system_id",
                    "jti",
                    "iat",
                    "nbf",
                    "exp",
                    "iss",
                    "aud",
                ]
            },
        )
    except jwt.PyJWTError as exc:
        raise AuthenticationError(
            "The customer session token is invalid or has expired."
        ) from exc

    if payload.get("type") != "customer_session":
        raise AuthenticationError(
            "The supplied token is not a customer session token."
        )

    try:
        external_customer_id = str(payload["sub"]).strip()
        conversation_id = UUID(str(payload["conversation_id"]))
        organization_id = UUID(str(payload["organization_id"]))
        connected_system_id = UUID(str(payload["connected_system_id"]))
        expires_at = datetime.fromtimestamp(
            float(payload["exp"]),
            tz=UTC,
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise AuthenticationError(
            "The customer session token contains invalid claims."
        ) from exc

    if not external_customer_id:
        raise AuthenticationError(
            "The customer session token subject is invalid."
        )

    return CustomerSessionClaims(
        external_customer_id=external_customer_id,
        conversation_id=conversation_id,
        organization_id=organization_id,
        connected_system_id=connected_system_id,
        expires_at=expires_at,
    )