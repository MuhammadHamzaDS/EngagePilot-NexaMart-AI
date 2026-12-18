import cv2
import numpy as np
import io

from PIL import Image, ImageOps


COLOR_PALETTES = {
    "warm": [
        ("Olive", "#808000"),
        ("Maroon", "#800000"),
        ("Beige", "#D8C3A5"),
        ("Brown", "#795548"),
        ("Ivory", "#FFFFF0"),
        ("Mustard", "#D4A017"),
    ],
    "cool": [
        ("Navy Blue", "#14213D"),
        ("Sky Blue", "#87CEEB"),
        ("Pink", "#FFC0CB"),
        ("Purple", "#800080"),
        ("Grey", "#808080"),
        ("White", "#FFFFFF"),
    ],
    "neutral": [
        ("Black", "#000000"),
        ("White", "#FFFFFF"),
        ("Navy Blue", "#14213D"),
        ("Green", "#008000"),
        ("Maroon", "#800000"),
        ("Beige", "#D8C3A5"),
    ],
}


def load_photo(file):
    raw = file.read(10 * 1024 * 1024 + 1)

    if len(raw) > 10 * 1024 * 1024:
        raise ValueError("Maximum image size is 10 MB.")

    with Image.open(io.BytesIO(raw)) as image:
        if image.format not in ("JPEG", "PNG", "WEBP"):
            raise ValueError("Use JPG, PNG or WEBP.")

        if image.width * image.height > 20000000:
            raise ValueError("Image resolution is too large.")

        image = ImageOps.exif_transpose(image)
        image = image.convert("RGB")
        image.thumbnail((1200, 1200))

        return np.array(image)


def analyze_photo(file):
    rgb = load_photo(file)

    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)

    detector = cv2.CascadeClassifier(
        cv2.data.haarcascades
        + "haarcascade_frontalface_default.xml"
    )

    if detector.empty():
        raise RuntimeError("Face detector unavailable.")

    faces = []

    attempts = [
        (gray, 1.1, 5),
        (cv2.equalizeHist(gray), 1.1, 5),
        (gray, 1.05, 4),
        (cv2.equalizeHist(gray), 1.05, 4),
    ]

    for frame, scale, neighbors in attempts:
        detected = detector.detectMultiScale(
            frame,
            scaleFactor=scale,
            minNeighbors=neighbors,
            minSize=(60, 60),
        )

        if len(detected) > 1:
            raise ValueError(
                "Multiple faces detected. Use a single-person portrait."
            )

        if len(detected) == 1:
            faces = detected
            break

    if len(faces) == 0:
        alternative = cv2.CascadeClassifier(
            cv2.data.haarcascades
            + "haarcascade_frontalface_alt2.xml"
        )

        if not alternative.empty():
            faces = alternative.detectMultiScale(
                gray,
                scaleFactor=1.05,
                minNeighbors=4,
                minSize=(60, 60),
            )

    if len(faces) != 1:
        raise ValueError(
            "Unable to detect exactly one face. "
            "Use a front-facing portrait."
        )

    x, y, w, h = map(int, faces[0])

    patches = [
        rgb[
            y + int(h * .18):y + int(h * .30),
            x + int(w * .35):x + int(w * .65)
        ],
        rgb[
            y + int(h * .53):y + int(h * .68),
            x + int(w * .18):x + int(w * .32)
        ],
        rgb[
            y + int(h * .53):y + int(h * .68),
            x + int(w * .68):x + int(w * .82)
        ],
    ]

    pixels = np.concatenate([
        patch.reshape(-1, 3)
        for patch in patches if patch.size
    ])

    brightness = pixels.mean(axis=1)

    valid = pixels[
        (brightness > 25) & (brightness < 245)
    ]

    if len(valid) < len(pixels) * .6:
        raise ValueError(
            "Lighting is unsuitable. Try natural daylight."
        )

    median = np.median(valid, axis=0).astype(np.uint8)

    lab = cv2.cvtColor(
        median.reshape(1, 1, 3),
        cv2.COLOR_RGB2LAB
    )[0, 0].astype(float)

    lightness = round(lab[0] * 100 / 255, 2)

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

    skin_hex = "#{:02X}{:02X}{:02X}".format(
        *map(int, median)
    )

    return {
        "estimated_skin_tone": tone,
        "sampled_color": skin_hex,
        "lightness": lightness,
        "undertone": "uncertain",
        "analysis_method": "OpenCV facial color sampling",
        "recommended_colors": recommend_colors("neutral"),
        "notice": (
            "Visible skin color is estimated from this photo. "
            "Lighting and camera settings affect the result. "
            "Undertone cannot be reliably determined "
            "from this image alone."
        ),
    }


def recommend_colors(preference="neutral"):
    if preference not in COLOR_PALETTES:
        raise ValueError("Invalid color preference.")

    return [
        {
            "name": name,
            "hex": hex_code,
        }
        for name, hex_code in COLOR_PALETTES[preference]
    ]
