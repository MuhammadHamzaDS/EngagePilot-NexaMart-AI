from datetime import UTC, datetime, timedelta
from hashlib import sha256
from secrets import token_urlsafe
from typing import Any
from uuid import UUID, uuid4

import jwt
from pwdlib import PasswordHash

from app.auth.exceptions import (
    AuthenticationConfigurationError,
    AuthenticationError,
)
from app.core.config import settings


_password_hash = PasswordHash.recommended()


def _get_jwt_secret() -> str:
    """Return the configured JWT signing key."""

    secret = settings.jwt_secret_key.get_secret_value()

    if len(secret) < 32:
        raise AuthenticationConfigurationError(
            "JWT_SECRET_KEY must contain at least 32 characters."
        )

    return secret


def hash_password(password: str) -> str:
    """Hash a password with the recommended password hashing algorithm."""

    return _password_hash.hash(password)


def verify_password(
    plain_password: str,
    password_hash: str,
) -> bool:
    """Return whether a plaintext password matches a stored hash."""

    return _password_hash.verify(
        plain_password,
        password_hash,
    )


def create_access_token(
    *,
    user_id: UUID,
) -> tuple[str, datetime]:
    """Create a short-lived signed access token."""

    issued_at = datetime.now(UTC)
    expires_at = issued_at + timedelta(
        minutes=settings.access_token_expire_minutes
    )

    payload: dict[str, Any] = {
        "sub": str(user_id),
        "type": "access",
        "jti": str(uuid4()),
        "iat": issued_at,
        "nbf": issued_at,
        "exp": expires_at,
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
    }

    encoded_token = jwt.encode(
        payload,
        _get_jwt_secret(),
        algorithm=settings.jwt_algorithm,
    )

    return encoded_token, expires_at


def decode_access_token(token: str) -> UUID:
    """Validate an access token and return its user ID."""

    try:
        payload = jwt.decode(
            token,
            _get_jwt_secret(),
            algorithms=[settings.jwt_algorithm],
            issuer=settings.jwt_issuer,
            audience=settings.jwt_audience,
            options={
                "require": [
                    "sub",
                    "type",
                    "jti",
                    "iat",
                    "nbf",
                    "exp",
                    "iss",
                    "aud",
                ],
            },
        )

    except jwt.PyJWTError as exc:
        raise AuthenticationError(
            "The access token is invalid or has expired."
        ) from exc

    if payload.get("type") != "access":
        raise AuthenticationError(
            "The supplied token is not an access token."
        )

    try:
        return UUID(str(payload["sub"]))
    except (KeyError, TypeError, ValueError) as exc:
        raise AuthenticationError(
            "The access token subject is invalid."
        ) from exc


def create_refresh_token() -> tuple[str, str, datetime]:
    """Create an opaque refresh token and its database hash."""

    raw_token = token_urlsafe(48)
    token_hash = hash_refresh_token(raw_token)
    expires_at = datetime.now(UTC) + timedelta(
        days=settings.refresh_token_expire_days
    )

    return raw_token, token_hash, expires_at


def hash_refresh_token(raw_token: str) -> str:
    """Return a deterministic SHA-256 hash for an opaque refresh token."""

    return sha256(
        raw_token.encode("utf-8")
    ).hexdigest()
