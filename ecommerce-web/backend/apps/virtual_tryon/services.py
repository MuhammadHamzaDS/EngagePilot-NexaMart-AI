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


def generate_tryon(person_image, garment_image):
    api_key = os.environ.get("FASHN_API_KEY", "").strip()

    if not api_key:
        raise RuntimeError("AI provider is not configured.")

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

    prediction = provider_request("run", api_key, payload)
    prediction_id = prediction.get("id")

    if not prediction_id or prediction.get("error"):
        raise RuntimeError("AI generation could not start.")

    deadline = time.monotonic() + 90

    while time.monotonic() < deadline:
        result = provider_request(
            "status/" + quote(prediction_id, safe=""),
            api_key,
        )

        status = result.get("status")

        if status == "completed":
            output = result.get("output") or []

            if output and output[0].startswith(
                "data:image/jpeg;base64,"
            ):
                return output[0]

            raise RuntimeError("AI returned an unexpected result.")

        if status not in ("starting", "in_queue", "processing"):
            raise RuntimeError("AI generation failed.")

        time.sleep(2)

    raise RuntimeError("AI generation timed out.")
