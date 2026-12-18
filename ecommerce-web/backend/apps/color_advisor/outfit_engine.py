from .color_library import color_distance


OUTFIT_TEMPLATES = [
    {
        "id": "eastern_classic",
        "name": "Classic Eastern",
        "occasion": "Traditional and daily wear",
        "roles": [
            ("Kurta", "eastern_wear"),
            ("Shalwar", "everyday_essentials"),
            ("Waistcoat", "formal_and_luxury"),
            ("Footwear", "accessory_colors"),
        ],
    },
    {
        "id": "western_casual",
        "name": "Modern Casual",
        "occasion": "Everyday western wear",
        "roles": [
            ("Top", "western_wear"),
            ("Bottom", "everyday_essentials"),
            ("Layer", "signature_colors"),
            ("Footwear", "accessory_colors"),
        ],
    },
    {
        "id": "executive",
        "name": "Executive Style",
        "occasion": "Office and business meetings",
        "roles": [
            ("Shirt", "summer_and_pastels"),
            ("Trousers", "everyday_essentials"),
            ("Blazer", "formal_and_luxury"),
            ("Footwear", "accessory_colors"),
        ],
    },
    {
        "id": "festive",
        "name": "Royal Festive",
        "occasion": "Wedding and celebrations",
        "roles": [
            ("Main Outfit", "festive_and_wedding"),
            ("Secondary Color", "everyday_essentials"),
            ("Accent", "statement_colors"),
            ("Accessories", "accessory_colors"),
        ],
    },
    {
        "id": "summer",
        "name": "Summer Elegance",
        "occasion": "Summer and daytime wear",
        "roles": [
            ("Main Outfit", "summer_and_pastels"),
            ("Secondary Color", "everyday_essentials"),
            ("Accent", "signature_colors"),
            ("Accessories", "accessory_colors"),
        ],
    },
    {
        "id": "winter",
        "name": "Winter Luxury",
        "occasion": "Winter and evening wear",
        "roles": [
            ("Main Outfit", "winter_and_deep_colors"),
            ("Bottom", "everyday_essentials"),
            ("Outerwear", "formal_and_luxury"),
            ("Accessories", "accessory_colors"),
        ],
    },
    {
        "id": "minimal",
        "name": "Minimal Luxury",
        "occasion": "Clean and sophisticated style",
        "roles": [
            ("Main Outfit", "everyday_essentials"),
            ("Secondary Color", "everyday_essentials"),
            ("Layer", "formal_and_luxury"),
            ("Accessories", "accessory_colors"),
        ],
    },
    {
        "id": "statement",
        "name": "Bold Statement",
        "occasion": "Party and creative styling",
        "roles": [
            ("Main Outfit", "statement_colors"),
            ("Bottom", "everyday_essentials"),
            ("Accent", "signature_colors"),
            ("Accessories", "accessory_colors"),
        ],
    },
]


def hue_distance(a, b):

    difference = abs(a - b) % 360

    return min(difference, 360 - difference)


def harmony_score(base, candidate):

    if base["chroma"] < 10 or candidate["chroma"] < 10:
        return 85.0

    hue_gap = hue_distance(
        base["hue"],
        candidate["hue"]
    )

    targets = [0, 30, 60, 120, 180]

    distance = min(
        abs(hue_gap - target)
        for target in targets
    )

    return max(0, 100 - distance * 2)


def combination_score(base, candidate):

    harmony = harmony_score(
        base, candidate
    )

    contrast = min(
        abs(
            base["lightness"]
            - candidate["lightness"]
        ) / 35,
        1.0
    ) * 100

    personal = candidate.get(
        "style_score", 50
    )

    return round(
        harmony * 0.45
        + contrast * 0.25
        + personal * 0.30,
        2
    )


def choose_color(
    candidates,
    selected,
    base=None
):

    available = []

    for color in candidates:

        if any(
            color["hex"] == item["hex"]
            for item in selected
        ):
            continue

        if any(
            color_distance(
                color["lab"], item["lab"]
            ) < 8
            for item in selected
        ):
            continue

        available.append(color)

    if not available:
        return None

    if base is None:

        return max(
            available,
            key=lambda c: c.get(
                "style_score", 50
            )
        )

    return max(
        available,
        key=lambda c: combination_score(
            base, c
        )
    )


def generate_outfits(palettes):

    outfits = []

    for template in OUTFIT_TEMPLATES:

        selected = []
        items = []

        base = None

        for role, category in template["roles"]:

            candidates = palettes.get(
                category, []
            )

            color = choose_color(
                candidates,
                selected,
                base
            )

            if color is None:
                continue

            if base is None:
                base = color

            selected.append(color)

            items.append({
                "role": role,
                "color_name": color["name"],
                "hex": color["hex"],
                "family": color["family"],
                "palette_category": category,
            })

        if len(items) != len(template["roles"]):
            continue

        outfits.append({
            "id": template["id"],
            "name": template["name"],
            "occasion": template["occasion"],
            "items": items,
            "styling_tip": (
                "Use the main color as the dominant shade "
                "and the remaining colors for layers, "
                "contrast and accessories."
            ),
        })

    return outfits
