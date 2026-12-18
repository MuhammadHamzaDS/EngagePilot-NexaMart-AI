from pathlib import Path
from functools import lru_cache
from threading import Lock
import io

import cv2
import numpy as np
import mediapipe as mp

from PIL import Image, ImageOps
from mediapipe.tasks import python
from mediapipe.tasks.python import vision


MODEL_PATH = (
    Path(__file__).resolve().parent
    / "ai_models"
    / "face_landmarker.task"
)

MODEL_LOCK = Lock()


@lru_cache(maxsize=1)
def get_landmarker():

    if not MODEL_PATH.is_file():
        raise RuntimeError("Face landmark model is missing.")

    options = vision.FaceLandmarkerOptions(
        base_options=python.BaseOptions(
            model_asset_path=str(MODEL_PATH)
        ),
        running_mode=vision.RunningMode.IMAGE,
        num_faces=2,
        min_face_detection_confidence=0.5,
        min_face_presence_confidence=0.5,
        output_face_blendshapes=False,
        output_facial_transformation_matrixes=False,
    )

    return vision.FaceLandmarker.create_from_options(options)


def load_image(file):

    file.seek(0)

    raw = file.read(10 * 1024 * 1024 + 1)

    if len(raw) > 10 * 1024 * 1024:
        raise ValueError("Maximum photo size is 10 MB.")

    with Image.open(io.BytesIO(raw)) as image:

        if image.format not in ("JPEG", "PNG", "WEBP"):
            raise ValueError("Use JPG, PNG or WEBP.")

        if image.width * image.height > 20000000:
            raise ValueError("Image resolution is too large.")

        image = ImageOps.exif_transpose(image)
        image = image.convert("RGB")

        if min(image.size) < 200:
            raise ValueError("Please upload a higher resolution photo.")

        image.thumbnail((1200, 1200))

        return np.ascontiguousarray(np.array(image))


def rgb_to_hex(rgb):

    return "#{:02X}{:02X}{:02X}".format(
        *map(int, rgb)
    )


def rgb_to_lab(rgb):

    pixel = np.array(
        rgb, dtype=np.float32
    ).reshape(1, 1, 3) / 255.0

    lab = cv2.cvtColor(
        pixel, cv2.COLOR_RGB2LAB
    )[0, 0]

    return [round(float(v), 2) for v in lab]


def sample_region(rgb, landmarks, indices):

    height, width = rgb.shape[:2]

    points = np.array([
        [
            int(landmarks[i].x * width),
            int(landmarks[i].y * height)
        ]
        for i in indices
    ], dtype=np.int32)

    points[:, 0] = np.clip(points[:, 0], 0, width - 1)
    points[:, 1] = np.clip(points[:, 1], 0, height - 1)

    mask = np.zeros((height, width), dtype=np.uint8)

    cv2.fillConvexPoly(
        mask,
        cv2.convexHull(points),
        255
    )

    pixels = rgb[mask > 0]

    if len(pixels) < 30:
        raise ValueError("Face is too small or partially covered.")

    brightness = pixels.mean(axis=1)

    valid = pixels[
        (brightness > 15) &
        (brightness < 245)
    ]

    if len(valid) < max(30, len(pixels) * 0.5):
        raise ValueError(
            "Facial lighting is unsuitable. Try natural daylight."
        )

    return valid


def analyze_face(file):

    rgb = load_image(file)

    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)

    mp_image = mp.Image(
        image_format=mp.ImageFormat.SRGB,
        data=rgb
    )

    with MODEL_LOCK:
        result = get_landmarker().detect(mp_image)

    faces = result.face_landmarks

    if len(faces) == 0:
        raise ValueError(
            "No face detected. Upload a clear front-facing portrait."
        )

    if len(faces) > 1:
        raise ValueError(
            "Multiple faces detected. Upload only your own portrait."
        )

    landmarks = faces[0]

    height, width = rgb.shape[:2]

    face_x = [p.x * width for p in landmarks]
    face_y = [p.y * height for p in landmarks]

    face_width = max(face_x) - min(face_x)
    face_height = max(face_y) - min(face_y)

    if min(face_width, face_height) < 100:
        raise ValueError(
            "Face is too far away. Upload a closer portrait."
        )

    regions = {
        "forehead": [10, 67, 109, 151, 338, 297],
        "left_cheek": [50, 101, 118, 117, 123],
        "right_cheek": [280, 330, 347, 346, 352],
    }

    samples = {}
    all_pixels = []

    for name, indices in regions.items():

        pixels = sample_region(
            rgb, landmarks, indices
        )

        median = np.median(
            pixels, axis=0
        ).astype(np.uint8)

        samples[name] = {
            "rgb": median.tolist(),
            "hex": rgb_to_hex(median),
            "lab": rgb_to_lab(median),
        }

        all_pixels.append(pixels)

    combined = np.concatenate(all_pixels)

    median = np.median(
        combined, axis=0
    ).astype(np.uint8)

    lab = rgb_to_lab(median)

    lightness, a, b = lab

    chroma = round(
        float(np.sqrt(a ** 2 + b ** 2)), 2
    )

    hue_angle = round(
        float(np.degrees(np.arctan2(b, a)) % 360), 2
    )

    if lightness >= 80:
        tone = "Fair"
    elif lightness >= 68:
        tone = "Light"
    elif lightness >= 55:
        tone = "Medium"
    elif lightness >= 43:
        tone = "Tan"
    elif lightness >= 30:
        tone = "Deep"
    else:
        tone = "Dark"

    region_lab = [
        np.array(item["lab"])
        for item in samples.values()
    ]

    variation = max(
        float(np.linalg.norm(x - y))
        for x in region_lab
        for y in region_lab
    )

    blur_score = float(
        cv2.Laplacian(gray, cv2.CV_64F).var()
    )

    brightness = float(gray.mean())

    warnings = []

    if blur_score < 40:
        warnings.append("Photo may be blurry.")

    if brightness < 45:
        warnings.append("Photo may be underexposed.")

    if brightness > 220:
        warnings.append("Photo may be overexposed.")

    if variation > 18:
        warnings.append(
            "Uneven facial colors or lighting detected."
        )

    from .appearance_engine import analyze_appearance

    appearance = analyze_appearance(
        rgb, landmarks, lab
    )

    return {
        "appearance": appearance,
        "estimated_skin_tone": tone,
        "sampled_color": rgb_to_hex(median),
        "rgb": median.tolist(),
        "lab": lab,
        "lightness": lightness,
        "chroma": chroma,
        "hue_angle": hue_angle,
        "undertone": "uncertain",
        "face_count": len(faces),
        "landmark_count": len(landmarks),
        "facial_regions": samples,
        "image_quality": {
            "brightness": round(brightness, 2),
            "sharpness": round(blur_score, 2),
            "color_variation": round(variation, 2),
            "warnings": warnings,
        },
        "analysis_method": "MediaPipe Facial Landmarks + CIELAB",
        "notice": (
            "Color estimates describe the uploaded photo. "
            "Lighting, camera settings and cosmetics may affect results."
        ),
    }
