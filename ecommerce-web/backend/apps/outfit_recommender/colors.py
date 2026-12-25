
import colorsys
import re


PALETTE = dict(
    black="000000",
    white="FFFFFF",
    grey="808080",
    navy_blue="14213D",
    beige="D8C3A5",
    brown="795548",
    olive="808000",
    maroon="800000",
    pink="FFC0CB",
    red="FF0000",
    green="008000",
    sky_blue="87CEEB",
    blue="0000FF",
    ivory="FFFFF0",
    cream="FFFDD0",
    gold="D4AF37",
    silver="C0C0C0",
    purple="800080",
    mustard="D4A017",
    yellow="FFFF00",
    orange="FFA500",
)


def resolve_color(name="", code=""):
    for raw in (code, name):

        if not isinstance(raw, str):
            continue

        key = re.sub(
            r"[\s_-]+",
            "_",
            raw.strip().casefold(),
        )

        aliases = {
            "gray": "grey",
            "navy": "navy_blue",
        }

        key = aliases.get(key, key)

        if key in PALETTE:
            return "#" + PALETTE[key]

        if re.fullmatch(
            r"#?[0-9a-f]{6}|#[0-9a-f]{3}",
            key,
        ):
            digits = key.lstrip("#")

            if len(digits) == 3:
                digits = "".join(
                    c * 2 for c in digits
                )

            return "#" + digits.upper()

    return None


def hls(code):
    return colorsys.rgb_to_hls(
        *(
            int(code[i:i+2], 16) / 255
            for i in (1, 3, 5)
        )
    )


def harmony(
    left,
    right,
    *,
    left_hex="",
    right_hex="",
):
    a = resolve_color(left, left_hex)
    b = resolve_color(right, right_hex)

    def result(score, rule):
        return {
            "score": score,
            "rule": rule,
            "colors": [a, b],
        }

    if not a or not b:
        return result(None, "unknown")

    if a == b:
        return result(78, "same_color")

    h1, l1, s1 = hls(a)
    h2, l2, s2 = hls(b)

    contrast = abs(l1 - l2)

    if (
        min(s1, s2) < .15
        or min(l1, l2) < .06
        or max(l1, l2) > .94
    ):
        return result(
            round(80 + 18 * contrast),
            "neutral",
        )

    if {a, b} == {"#800000", "#D8C3A5"}:
        return result(92, "maroon_beige")

    gap = abs(h1 - h2) * 360
    angle = min(gap, 360 - gap)

    if angle <= 15:
        return result(85, "tonal")

    if angle <= 45:
        return result(82, "analogous")

    if angle >= 155:
        return result(88, "complementary")

    if 105 <= angle <= 135:
        return result(76, "triadic_pair")

    return result(60, "mixed")


RULE_DESCRIPTIONS = {
    "neutral": "Balanced neutral color combination.",
    "same_color": "Coordinated monochromatic styling.",
    "tonal": "Similar shades create a cohesive look.",
    "analogous": "Neighboring hues create a soft combination.",
    "complementary": "Contrasting hues create a bold look.",
    "triadic_pair": "A colorful, expressive combination.",
    "mixed": "A more experimental color combination.",
    "maroon_beige": "Rich maroon balanced with soft beige.",
    "unknown": "Color information is unavailable.",
}


def color_compatibility(
    first_color,
    second_color,
    *,
    first_hex="",
    second_hex="",
):
    data = harmony(
        first_color,
        second_color,
        left_hex=first_hex,
        right_hex=second_hex,
    )

    score = data["score"]

    if score is None:
        label = "Not assessed"

    elif score >= 90:
        label = "Excellent"

    elif score >= 80:
        label = "Very Good"

    elif score >= 70:
        label = "Good"

    else:
        label = "Experimental"

    return {
        **data,
        "label": label,
        "reason": RULE_DESCRIPTIONS[data["rule"]],
        "assessed": score is not None,
    }


def rank_colors(base_color, candidates):
    results = []

    for candidate in candidates:

        match = color_compatibility(
            base_color,
            candidate,
        )

        results.append({
            "color": candidate,
            **match,
        })

    return sorted(
        results,
        key=lambda item: (
            item["score"] is None,
            -(item["score"] or 0),
            str(item["color"]).casefold(),
        ),
    )
