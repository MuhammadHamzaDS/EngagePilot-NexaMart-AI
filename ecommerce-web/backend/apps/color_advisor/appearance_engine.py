import cv2
import numpy as np

from .face_engine import (
    rgb_to_hex,
    rgb_to_lab,
)


def sample_iris(rgb, landmarks, indices):

    height, width = rgb.shape[:2]

    points = np.array([
        [
            landmarks[i].x * width,
            landmarks[i].y * height
        ]
        for i in indices
    ], dtype=np.float32)

    center = points.mean(axis=0)

    radius = float(np.mean(
        np.linalg.norm(
            points - center, axis=1
        )
    ))

    if radius < 4:
        return None

    yy, xx = np.ogrid[:height, :width]

    distance = np.sqrt(
        (xx - center[0]) ** 2
        + (yy - center[1]) ** 2
    )

    mask = (
        (distance >= radius * 0.40)
        & (distance <= radius * 0.80)
    )

    pixels = rgb[mask]

    if len(pixels) < 15:
        return None

    brightness = pixels.mean(axis=1)

    valid = pixels[
        (brightness > 15)
        & (brightness < 220)
    ]

    if len(valid) < 15:
        return None

    median = np.median(
        valid, axis=0
    ).astype(np.uint8)

    return {
        "hex": rgb_to_hex(median),
        "rgb": median.tolist(),
        "lab": rgb_to_lab(median),
    }


def analyze_appearance(rgb, landmarks, skin_lab):

    height, width = rgb.shape[:2]

    left_iris = None
    right_iris = None

    if len(landmarks) >= 478:

        left_iris = sample_iris(
            rgb,
            landmarks,
            [469, 470, 471, 472]
        )

        right_iris = sample_iris(
            rgb,
            landmarks,
            [474, 475, 476, 477]
        )

    iris_samples = [
        item for item in [
            left_iris, right_iris
        ]
        if item is not None
    ]

    iris_color = None

    if iris_samples:

        median = np.median(
            [item["rgb"] for item in iris_samples],
            axis=0
        ).astype(np.uint8)

        iris_color = {
            "hex": rgb_to_hex(median),
            "lab": rgb_to_lab(median),
        }

    face_outline = [
        10, 338, 297, 332, 284,
        251, 389, 356, 454, 323,
        361, 288, 397, 365, 379,
        378, 400, 377, 152, 148,
        176, 149, 150, 136, 172,
        58, 132, 93, 234, 127,
        162, 21, 54, 103, 67, 109
    ]

    points = np.array([
        [
            int(landmarks[i].x * width),
            int(landmarks[i].y * height)
        ]
        for i in face_outline
    ], dtype=np.int32)

    mask = np.zeros(
        (height, width),
        dtype=np.uint8
    )

    cv2.fillPoly(mask, [points], 255)

    gray = cv2.cvtColor(
        rgb, cv2.COLOR_RGB2GRAY
    )

    facial_pixels = gray[mask > 0]

    if len(facial_pixels) < 100:
        contrast = None
        contrast_level = "Uncertain"

    else:

        low = float(np.percentile(
            facial_pixels, 10
        ))

        high = float(np.percentile(
            facial_pixels, 90
        ))

        contrast = round(
            (high - low) * 100 / 255,
            2
        )

        if contrast < 25:
            contrast_level = "Low"

        elif contrast < 45:
            contrast_level = "Medium"

        else:
            contrast_level = "High"

    skin_iris_difference = None

    if iris_color:

        skin_iris_difference = round(
            abs(
                skin_lab[0]
                - iris_color["lab"][0]
            ),
            2
        )

    return {
        "facial_contrast": contrast,
        "contrast_level": contrast_level,
        "visible_iris_color": iris_color,
        "skin_iris_lightness_difference": (
            skin_iris_difference
        ),
        "hair_color": None,
        "hair_analysis_status": (
            "Not estimated without hair segmentation"
        ),
        "notice": (
            "Appearance measurements are photo-based "
            "estimates affected by lighting, makeup, "
            "shadows and image resolution."
        ),
    }
