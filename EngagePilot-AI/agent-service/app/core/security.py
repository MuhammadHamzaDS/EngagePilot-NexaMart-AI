import json
from typing import Any

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings


class CredentialEncryptionError(Exception):
    """Raised when credential encryption or decryption fails."""


class CredentialEncryptionService:
    """Encrypt and decrypt connection credential payloads."""

    def __init__(self) -> None:
        """Initialize Fernet using the configured encryption key."""

        encryption_key = (
            settings.credential_encryption_key
            .get_secret_value()
            .encode("utf-8")
        )

        try:
            self._fernet = Fernet(encryption_key)
        except (TypeError, ValueError) as exc:
            raise RuntimeError(
                "CREDENTIAL_ENCRYPTION_KEY is invalid. "
                "Generate a valid Fernet key."
            ) from exc

    def encrypt_payload(
        self,
        payload: dict[str, str],
    ) -> str:
        """Encrypt a credential dictionary into a database-safe string."""

        try:
            serialized_payload = json.dumps(
                payload,
                ensure_ascii=True,
                separators=(",", ":"),
                sort_keys=True,
            ).encode("utf-8")

            return self._fernet.encrypt(
                serialized_payload
            ).decode("utf-8")

        except (TypeError, ValueError) as exc:
            raise CredentialEncryptionError(
                "Credential payload could not be encrypted."
            ) from exc

    def decrypt_payload(
        self,
        encrypted_payload: str,
    ) -> dict[str, str]:
        """Decrypt and validate an encrypted credential payload."""

        try:
            decrypted_bytes = self._fernet.decrypt(
                encrypted_payload.encode("utf-8")
            )

            payload: Any = json.loads(
                decrypted_bytes.decode("utf-8")
            )

        except (
            InvalidToken,
            UnicodeDecodeError,
            json.JSONDecodeError,
        ) as exc:
            raise CredentialEncryptionError(
                "Credential payload could not be decrypted."
            ) from exc

        if not isinstance(payload, dict):
            raise CredentialEncryptionError(
                "Decrypted credentials have an invalid format."
            )

        validated_payload: dict[str, str] = {}

        for key, value in payload.items():
            if not isinstance(key, str) or not isinstance(
                value,
                str,
            ):
                raise CredentialEncryptionError(
                    "Decrypted credentials contain invalid values."
                )

            validated_payload[key] = value

        return validated_payload


credential_encryption_service = CredentialEncryptionService()