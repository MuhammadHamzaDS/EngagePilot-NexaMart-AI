import base64
import io
import json
import time
import os
from urllib.request import Request, urlopen
from urllib.parse import quote
from PIL import Image, ImageOps


def encode_image(file):
    raw = file.read(10 * 1024 * 1024 + 1)

    if len(raw) > 10 * 1024 * 1024:
        raise ValueError("Image must be smaller than 10 MB.")

    with Image.open(io.BytesIO(raw)) as image:
        if image.format not in ("JPEG", "PNG", "WEBP"):
            raise ValueError("Use JPG, PNG or WEBP.")

        if image.width * image.height > 20000000:
            raise ValueError("Image resolution is too large.")

        image = ImageOps.exif_transpose(image)
        image = image.convert("RGB")
        image.thumbnail((1536, 1536))

        buffer = io.BytesIO()
        image.save(buffer, format="JPEG", quality=90)

    encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
    return "data:image/jpeg;base64," + encoded


def provider_request(path, api_key, payload=None):
    data = None if payload is None else json.dumps(payload).encode()

    request = Request(
        "https://api.fashn.ai/v1/" + path,
        data=data,
        headers={
            "Authorization": "Bearer " + api_key,
            "Content-Type": "application/json",
        },
        method="GET" if payload is None else "POST",
    )

    with urlopen(request, timeout=30) as response:
        return json.loads(response.read(15000000))


class TryOnError(Exception):
    def __init__(self, message, status=502, wait=0):
        super().__init__(message)
        self.status = status
        self.wait = wait


def generate_tryon(person_image, garment_image):
    from urllib.error import HTTPError, URLError

    key = os.environ.get(
        "FASHN_API_KEY", ""
    ).strip()

    if not key:
        raise TryOnError(
            "Virtual Try-On is not configured.",
            503,
        )

    payload = {
        "model_name": "tryon-v1.6",
        "inputs": {
            "model_image": person_image,
            "garment_image": garment_image,
            "category": "auto",
            "mode": "balanced",
            "garment_photo_type": "auto",
            "moderation_level": "conservative",
            "num_samples": 1,
            "output_format": "jpeg",
            "return_base64": True,
        },
    }

    def call(path, body=None):
        data = (
            json.dumps(body).encode()
            if body is not None else None
        )

        request = Request(
            "https://api.fashn.ai/v1/" + path,
            data=data,
            headers={
                "Authorization": "Bearer " + key,
                "Content-Type": "application/json",
            },
            method="POST" if body is not None else "GET",
        )

        with urlopen(request, timeout=30) as response:
            return json.loads(response.read(15000000))

    try:
        prediction = call("run", payload)

    except HTTPError as exc:
        messages = {
            400: "The AI provider rejected the image request.",
            401: "AI provider authentication failed.",
            402: "AI provider credits are unavailable.",
            403: "AI provider access is restricted.",
            413: "The uploaded image is too large.",
            422: "The AI provider could not accept these images.",
            429: "AI provider is busy. Please wait.",
        }

        if exc.code in messages:
            wait = 0

            if exc.code == 429:
                retry = exc.headers.get("Retry-After", "30")
                wait = (
                    min(600, max(1, int(retry)))
                    if retry.isdigit() else 30
                )

            raise TryOnError(
                messages[exc.code],
                429 if exc.code == 429 else 502,
                wait,
            ) from exc

        raise TryOnError(
            "Provider response uncertain. Check your generation history.",
            502, 120,
        ) from exc

    except (URLError, TimeoutError, OSError, ValueError) as exc:
        raise TryOnError(
            "Connection interrupted. Your image may still be processing.",
            504, 120,
        ) from exc

    prediction_id = prediction.get("id")

    if not prediction_id:
        raise TryOnError(
            "AI provider did not return a generation ID.",
            502, 120,
        )

    deadline = time.monotonic() + 90

    while time.monotonic() < deadline:

        try:
            result = call(
                "status/" + quote(str(prediction_id), safe="")
            )

        except (HTTPError, URLError, TimeoutError,
                OSError, ValueError) as exc:
            raise TryOnError(
                "Unable to confirm the result. Check generation history.",
                504, 120,
            ) from exc

        status = result.get("status")

        if status == "completed":
            output = result.get("output") or []

            if (
                isinstance(output, list)
                and output
                and isinstance(output[0], str)
                and output[0].startswith(
                    ("data:image/jpeg;base64,",
                     "data:image/png;base64,")
                )
            ):
                return output[0]

            raise TryOnError(
                "Generation completed but the preview could not be loaded.",
                502, 120,
            )

        if status in ("failed", "canceled", "cancelled"):
            error = result.get("error") or {}

            if isinstance(error, dict):
                name = str(
                    error.get("name")
                    or error.get("code")
                    or ""
                )
            else:
                name = str(error)

            if "pose" in name.casefold():
                raise TryOnError(
                    "Body pose not detected. Upload a clear, "
                    "front-facing full-body photo.",
                    422,
                )

            if "moderation" in name.casefold():
                raise TryOnError(
                    "This image could not be accepted. "
                    "Please choose another suitable photo.",
                    422,
                )

            raise TryOnError(
                "AI generation failed. Try a different clear photo.",
                422,
            )

        if status not in (
            "starting", "in_queue", "processing",
        ):
            raise TryOnError(
                "Unexpected provider status. Check generation history.",
                502, 120,
            )

        time.sleep(2)

    raise TryOnError(
        "Generation is taking longer than expected. "
        "Check generation history before retrying.",
        504, 120,
    )
