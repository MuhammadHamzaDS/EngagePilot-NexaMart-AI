import colorsys

import cv2
import numpy as np

from functools import lru_cache


BASE_COLORS = {
    "Red": "#C62828",
    "Maroon": "#800000",
    "Pink": "#E75480",
    "Rose": "#C08081",
    "Coral": "#FF7F50",
    "Orange": "#E67E22",
    "Rust": "#B7410E",
    "Peach": "#FFCBA4",
    "Yellow": "#F4D03F",
    "Mustard": "#D4A017",
    "Gold": "#D4AF37",
    "Olive": "#808000",
    "Green": "#228B22",
    "Emerald": "#009B77",
    "Mint": "#98FF98",
    "Teal": "#008080",
    "Turquoise": "#40E0D0",
    "Sky Blue": "#87CEEB",
    "Blue": "#4169E1",
    "Navy Blue": "#14213D",
    "Purple": "#800080",
    "Lavender": "#B57EDC",
    "Plum": "#673147",
    "Brown": "#795548",
    "Chocolate": "#51331B",
    "Beige": "#D8C3A5",
    "Cream": "#FFFDD0",
    "Grey": "#808080",
    "Black": "#111111",
    "White": "#FFFFFF",
}


SHADE_NAMES = [
    "Ultra Deep",
    "Deep",
    "Dark",
    "Rich",
    "Classic",
    "Medium",
    "Soft",
    "Muted",
    "Light",
    "Pastel",
    "Pale",
    "Mist",
]


LIGHTNESS_LEVELS = [
    0.12, 0.19, 0.26, 0.34,
    0.42, 0.50, 0.58, 0.65,
    0.72, 0.80, 0.88, 0.95
]


def hex_to_rgb(value):

    value = value.lstrip("#")

    return [
        int(value[i:i + 2], 16)
        for i in (0, 2, 4)
    ]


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

    return [
        round(float(value), 2)
        for value in lab
    ]


def color_distance(lab1, lab2):

    return round(float(np.linalg.norm(
        np.array(lab1) - np.array(lab2)
    )), 3)


@lru_cache(maxsize=1)
def build_color_library():

    library = []

    for family, base_hex in BASE_COLORS.items():

        rgb = hex_to_rgb(base_hex)

        h, _, s = colorsys.rgb_to_hls(
            *[v / 255.0 for v in rgb]
        )

        for index, lightness in enumerate(
            LIGHTNESS_LEVELS
        ):

            saturation = s

            if index >= 7:
                saturation *= 0.75

            if index >= 9:
                saturation *= 0.70

            if family == "Black":
                lightness = 0.02 + index * 0.018

            elif family == "White":
                lightness = 0.82 + index * 0.016

            elif family == "Grey":
                saturation = 0

            shade_rgb = [
                round(v * 255)
                for v in colorsys.hls_to_rgb(
                    h, lightness, saturation
                )
            ]

            lab = rgb_to_lab(shade_rgb)

            chroma = round(
                float(np.hypot(lab[1], lab[2])), 2
            )

            library.append({
                "id": (
                    family.lower().replace(" ", "_")
                    + "_" + str(index + 1)
                ),
                "name": SHADE_NAMES[index] + " " + family,
                "family": family,
                "hex": rgb_to_hex(shade_rgb),
                "rgb": shade_rgb,
                "lab": lab,
                "lightness": lab[0],
                "chroma": chroma,
                "hue": round(h * 360, 2),
                "saturation": round(saturation, 3),
            })

    return library


def get_color_family(family):

    return [
        color
        for color in build_color_library()
        if color["family"].casefold() == family.casefold()
    ]


def find_nearest_colors(hex_value, limit=5):

    target = rgb_to_lab(
        hex_to_rgb(hex_value)
    )

    ranked = []

    for color in build_color_library():

        item = dict(color)

        item["distance"] = color_distance(
            target, color["lab"]
        )

        ranked.append(item)

    ranked.sort(
        key=lambda item: item["distance"]
    )

    return ranked[:limit]
