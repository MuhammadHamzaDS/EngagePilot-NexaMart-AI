
import colorsys

import numpy as np

from PIL import Image

from apps.outfit_recommender.colors import (
    PALETTE,
    rank_colors,
)


COLOR_LIBRARY = {
    "Black": "#000000",
    "Charcoal": "#36454F",
    "Dark Grey": "#555555",
    "Grey": "#808080",
    "Silver": "#C0C0C0",
    "Light Grey": "#D3D3D3",
    "White": "#FFFFFF",
    "Ivory": "#FFFFF0",
    "Cream": "#FFFDD0",
    "Beige": "#D8C3A5",
    "Sand": "#C2B280",
    "Camel": "#C19A6B",
    "Tan": "#D2B48C",
    "Brown": "#795548",
    "Chocolate": "#5C3317",
    "Coffee": "#6F4E37",
    "Red": "#FF0000",
    "Maroon": "#800000",
    "Burgundy": "#800020",
    "Rust": "#B7410E",
    "Coral": "#FF7F50",
    "Orange": "#FFA500",
    "Peach": "#FFCBA4",
    "Mustard": "#D4A017",
    "Gold": "#D4AF37",
    "Yellow": "#FFFF00",
    "Olive": "#808000",
    "Green": "#008000",
    "Emerald": "#00875A",
    "Forest Green": "#228B22",
    "Sage Green": "#9CAF88",
    "Mint Green": "#98FF98",
    "Teal": "#008080",
    "Turquoise": "#40E0D0",
    "Navy Blue": "#14213D",
    "Midnight Blue": "#000080",
    "Royal Blue": "#4169E1",
    "Blue": "#0000FF",
    "Sky Blue": "#87CEEB",
    "Denim Blue": "#4A6FA5",
    "Powder Blue": "#B0E0E6",
    "Purple": "#800080",
    "Lavender": "#E6E6FA",
    "Lilac": "#C8A2C8",
    "Plum": "#673147",
    "Pink": "#FFC0CB",
    "Dusty Rose": "#C08081",
    "Hot Pink": "#FF69B4",
    "Magenta": "#FF00FF",
    "Rose Gold": "#B76E79",
}


def hex_to_rgb(value):

    value = value.lstrip("#")

    return tuple(
        int(value[index:index + 2], 16)
        for index in (0, 2, 4)
    )


def nearest(rgb):

    red, green, blue = map(int, rgb)

    maximum = max(red, green, blue)
    minimum = min(red, green, blue)

    spread = maximum - minimum

    brightness = (
        0.2126 * red
        + 0.7152 * green
        + 0.0722 * blue
    )

    # Detect neutral shades before RGB distance matching.

    if maximum <= 42 and spread <= 10:
        return "Black"

    if spread <= 10:

        if brightness >= 245:
            return "White"

        if brightness >= 202:
            return "Light Grey"

        if brightness >= 160:
            return "Silver"

        if brightness >= 105:
            return "Grey"

        if brightness >= 65:
            return "Dark Grey"

        return "Charcoal"


    rgb = np.asarray(
        rgb,
        dtype=np.float64,
    )

    return min(
        COLOR_LIBRARY,
        key=lambda name: float(
            np.linalg.norm(
                rgb - np.array(
                    hex_to_rgb(COLOR_LIBRARY[name])
                )
            )
        ),
    )


def color_family(rgb):

    r, g, b = rgb

    hue, saturation, brightness = colorsys.rgb_to_hsv(
        r / 255,
        g / 255,
        b / 255,
    )

    hue *= 360

    if brightness < .17 or saturation < .15:
        return "Neutral"

    if hue < 15 or hue >= 345:
        return "Red"

    if hue < 45:

        if brightness < .65:
            return "Brown"

        return "Orange"

    if hue < 70:
        return "Yellow"

    if hue < 165:
        return "Green"

    if hue < 195:
        return "Teal"

    if hue < 255:
        return "Blue"

    if hue < 290:
        return "Purple"

    return "Pink"


def detect_colors(file):

    file.seek(0)

    try:

        with Image.open(file) as im:

            if im.width * im.height > 20_000_000:
                raise ValueError("Image too large.")

            im.thumbnail((256, 256))

            rgb = np.asarray(
                im.convert("RGB"),
                dtype=np.int32,
            )

    finally:
        file.seek(0)

    h, w = rgb.shape[:2]

    if min(h, w) < 10:
        raise ValueError("Image too small.")

    y, x = np.indices((h, w))

    edge = np.minimum.reduce([
        (x + .5) / w,
        (w - x - .5) / w,
        (y + .5) / h,
        (h - y - .5) / h,
    ])

    border = rgb[edge < .06]

    background = np.median(
        border,
        axis=0,
    )

    distance = np.linalg.norm(
        rgb - background,
        axis=2,
    )

    center = edge >= .15

    mask = center

    method = "center"

    warnings = []

    if np.mean(
        distance[edge < .06] < 26
    ) >= .8:

        foreground = distance > 38

        if foreground[edge >= .35].mean() >= .45:

            mask = foreground & (edge >= .06)

            method = "border_filtered"

    if method == "center":

        warnings.append(
            "Background separation was uncertain. "
            "Please confirm the detected color."
        )

    pixels = rgb[mask].astype("uint8")

    if len(pixels) < 20:
        raise ValueError(
            "Insufficient clothing pixels."
        )

    strip = Image.fromarray(
        pixels.reshape(-1, 1, 3)
    )

    reduced = np.asarray(
        strip.quantize(colors=12).convert("RGB")
    ).reshape(-1, 3)

    shades, counts = np.unique(
        reduced,
        axis=0,
        return_counts=True,
    )

    groups = []

    for index in counts.argsort()[::-1]:

        shade = shades[index].astype(float)

        count = int(counts[index])

        for group in groups:

            if np.linalg.norm(group[0] - shade) < 40:

                group[0] = (
                    group[0] * group[1]
                    + shade * count
                ) / (group[1] + count)

                group[1] += count

                break

        else:

            groups.append([shade, count])

    groups.sort(
        key=lambda pair: -pair[1]
    )

    colors = []

    for shade, count in groups[:5]:

        if colors and count < len(pixels) * .05:
            continue

        r, g, b = map(
            int,
            np.rint(shade),
        )

        colors.append({
            "name": nearest((r, g, b)),
            "hex": f"#{r:02X}{g:02X}{b:02X}",
            "family": color_family((r, g, b)),
            "share": round(
                100 * count / len(pixels),
                1,
            ),
        })

    if not colors:
        raise ValueError(
            "Unable to extract colors."
        )

    dominant = colors[0]

    if dominant["share"] < 45:

        warnings.append(
            "Multiple prominent colors were detected."
        )

    candidates = [
        name.replace("_", " ").title()
        for name, code in PALETTE.items()
        if (
            "#" + code.upper()
            != dominant["hex"].upper()
            and name.replace("_", " ").casefold()
            != dominant["name"].casefold()
        )
    ]

    ranked = rank_colors(
        dominant["hex"],
        candidates,
    )

    matching = []

    for item in ranked[:8]:

        key = item["color"].lower().replace(
            " ", "_"
        )

        matching.append({
            "name": item["color"],
            "hex": "#" + PALETTE[key],
            "score": item["score"],
            "reason": item["reason"],
        })

    return {
        "dominant_color": dominant,
        "colors": colors,
        "matching_colors": matching,
        "method": method,
        "warnings": warnings,
        "notice": (
            "Colors are estimated from sampled image pixels. "
            "Lighting and background can affect the result."
        ),
    }
