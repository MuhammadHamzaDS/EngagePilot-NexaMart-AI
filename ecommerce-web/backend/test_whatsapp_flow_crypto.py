import base64
import json
import os
import secrets
import urllib.request
from pathlib import Path

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


BASE_URL = "http://127.0.0.1:8001"
ENDPOINT = BASE_URL + "/api/whatsapp/flows/endpoint/"

key_folder = (
    Path(os.environ["LOCALAPPDATA"])
    / "NexaMart"
    / "WhatsAppFlows"
)

public_key = serialization.load_pem_public_key(
    (key_folder / "public.pem").read_bytes()
)

aes_key = secrets.token_bytes(16)
iv = secrets.token_bytes(16)

flow_request = {
    "version": "3.0",
    "action": "ping"
}

plaintext = json.dumps(flow_request).encode("utf-8")

encrypted_data = AESGCM(aes_key).encrypt(
    iv,
    plaintext,
    None
)

encrypted_aes_key = public_key.encrypt(
    aes_key,
    padding.OAEP(
        mgf=padding.MGF1(hashes.SHA256()),
        algorithm=hashes.SHA256(),
        label=None
    )
)

payload = {
    "encrypted_aes_key": base64.b64encode(
        encrypted_aes_key
    ).decode(),
    "encrypted_flow_data": base64.b64encode(
        encrypted_data
    ).decode(),
    "initial_vector": base64.b64encode(
        iv
    ).decode()
}

request = urllib.request.Request(
    ENDPOINT,
    data=json.dumps(payload).encode("utf-8"),
    headers={
        "Content-Type": "application/json"
    },
    method="POST"
)

with urllib.request.urlopen(request, timeout=15) as response:
    encrypted_response = response.read().decode()

flipped_iv = bytes(value ^ 0xFF for value in iv)

decrypted_response = AESGCM(aes_key).decrypt(
    flipped_iv,
    base64.b64decode(encrypted_response),
    None
)

result = json.loads(decrypted_response)

print("HTTP request successful")
print("Decrypted response:", result)

assert result == {
    "data": {
        "status": "active"
    }
}

print("SUCCESS: WhatsApp Flow encryption test passed!")
