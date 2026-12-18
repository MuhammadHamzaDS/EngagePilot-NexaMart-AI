import base64
import json
import os
from pathlib import Path

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


def get_private_key():
    key_path = (
        Path(os.environ["LOCALAPPDATA"])
        / "NexaMart"
        / "WhatsAppFlows"
        / "private.pem"
    )

    if not key_path.is_file():
        raise FileNotFoundError(
            "WhatsApp Flow private key not found."
        )

    private_key = serialization.load_pem_private_key(
        key_path.read_bytes(),
        password=None,
    )

    return private_key


def decrypt_flow_request(payload):
    required_fields = (
        "encrypted_aes_key",
        "encrypted_flow_data",
        "initial_vector",
    )

    if not isinstance(payload, dict):
        raise ValueError("Invalid Flow request.")

    for field in required_fields:
        if not isinstance(payload.get(field), str):
            raise ValueError(
                f"Missing or invalid field: {field}"
            )

    private_key = get_private_key()

    encrypted_aes_key = base64.b64decode(
        payload["encrypted_aes_key"],
        validate=True,
    )

    aes_key = private_key.decrypt(
        encrypted_aes_key,
        padding.OAEP(
            mgf=padding.MGF1(
                algorithm=hashes.SHA256()
            ),
            algorithm=hashes.SHA256(),
            label=None,
        ),
    )

    if len(aes_key) != 16:
        raise ValueError("Invalid AES key length.")

    encrypted_data = base64.b64decode(
        payload["encrypted_flow_data"],
        validate=True,
    )

    iv = base64.b64decode(
        payload["initial_vector"],
        validate=True,
    )

    if len(iv) != 16:
        raise ValueError("Invalid IV length.")

    plaintext = AESGCM(aes_key).decrypt(
        iv,
        encrypted_data,
        None,
    )

    decrypted_data = json.loads(
        plaintext.decode("utf-8")
    )

    if not isinstance(decrypted_data, dict):
        raise ValueError("Invalid decrypted JSON.")

    return decrypted_data, aes_key, iv


def encrypt_flow_response(response, aes_key, iv):
    if not isinstance(response, dict):
        raise ValueError("Response must be a dictionary.")

    flipped_iv = bytes(
        byte ^ 0xFF for byte in iv
    )

    plaintext = json.dumps(
        response,
        separators=(",", ":"),
    ).encode("utf-8")

    encrypted = AESGCM(aes_key).encrypt(
        flipped_iv,
        plaintext,
        None,
    )

    return base64.b64encode(
        encrypted
    ).decode("ascii")
