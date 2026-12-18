import math

from .face_engine import analyze_face
from .color_library import build_color_library


SEASON_PROFILES = {
    "Light Spring": (76, 35, "warm"),
    "True Spring": (64, 50, "warm"),
    "Bright Spring": (58, 65, "warm"),

    "Light Summer": (78, 24, "cool"),
    "True Summer": (62, 30, "cool"),
    "Soft Summer": (56, 20, "cool"),

    "Soft Autumn": (58, 24, "warm"),
    "True Autumn": (49, 40, "warm"),
    "Deep Autumn": (32, 35, "warm"),

    "Deep Winter": (28, 40, "cool"),
    "True Winter": (48, 55, "cool"),
    "Bright Winter": (60, 70, "cool"),
}


NEUTRAL_FAMILIES = {
    "Black", "White", "Grey",
    "Beige", "Cream", "Brown", "Chocolate"
}


WARM_FAMILIES = {
    "Orange", "Rust", "Peach", "Yellow",
    "Mustard", "Gold", "Olive", "Coral",
    "Brown", "Chocolate", "Cream"
}


COOL_FAMILIES = {
    "Blue", "Sky Blue", "Navy Blue",
    "Purple", "Lavender", "Pink", "Plum"
}


CATEGORY_RULES = {
    "signature_colors": (None, 25, 80, 15, 90, 12),

    "everyday_essentials": (
        NEUTRAL_FAMILIES, 25, 92, 0, 40, 10
    ),

    "formal_and_luxury": (
        {"Navy Blue", "Maroon", "Black", "Plum",
         "Emerald", "Grey", "Chocolate", "Teal"},
        15, 60, 0, 75, 10
    ),

    "eastern_wear": (
        {"Maroon", "Olive", "Cream", "Mustard",
         "Rust", "Green", "Gold", "Beige",
         "White", "Teal"},
        25, 95, 0, 80, 10
    ),

    "western_wear": (
        {"Blue", "Navy Blue", "Grey", "Black",
         "White", "Brown", "Beige", "Green"},
        20, 95, 0, 70, 10
    ),

    "festive_and_wedding": (
        {"Gold", "Emerald", "Maroon", "Plum",
         "Red", "Teal", "Purple", "Rose"},
        25, 85, 15, 100, 10
    ),

    "summer_and_pastels": (
        None, 70, 96, 5, 45, 8
    ),

    "winter_and_deep_colors": (
        None, 10, 45, 5, 80, 8
    ),

    "accessory_colors": (
        {"Gold", "Brown", "Chocolate", "Grey",
         "Black", "Beige", "Maroon"},
        15, 85, 0, 80, 8
    ),

    "statement_colors": (
        None, 35, 80, 40, 130, 8
    ),
}


def rank_color(color, analysis):

    skin_l = analysis["lightness"]

    appearance = analysis.get(
        "appearance", {}
    )

    level = appearance.get(
        "contrast_level", "Uncertain"
    )

    target_contrast = {
        "Low": 18,
        "Medium": 30,
        "High": 45,
        "Uncertain": 30,
    }.get(level, 30)

    target_c = max(
        18, min(
            65,
            analysis["chroma"] + (
                20 if level == "High" else 8
            )
        )
    )

    actual_contrast = abs(
        color["lightness"] - skin_l
    )

    contrast_score = math.exp(
        -abs(
            actual_contrast - target_contrast
        ) / 25
    )

    chroma_score = math.exp(
        -abs(
            color["chroma"] - target_c
        ) / 35
    )

    versatility_score = (
        0.9 if color["family"] in NEUTRAL_FAMILIES
        else 0.75
    )

    score = (
        contrast_score * 0.50
        + chroma_score * 0.35
        + versatility_score * 0.15
    )

    return round(score * 100, 2)


def rank_seasons(analysis):

    target_l = max(
        30, min(75, 100 - analysis["lightness"] + 15)
    )

    target_c = max(
        18, min(55, analysis["chroma"] + 12)
    )

    profiles = []

    for name, profile in SEASON_PROFILES.items():

        lightness, chroma, temperature = profile

        distance = math.sqrt(
            ((target_l - lightness) / 30) ** 2
            + ((target_c - chroma) / 40) ** 2
        )

        profiles.append({
            "name": name,
            "palette_temperature": temperature,
            "ranking_distance": round(distance, 3),
        })

    profiles.sort(
        key=lambda item: item["ranking_distance"]
    )

    return profiles[:3]


def select_diverse_colors(colors, limit):

    selected = []
    family_counts = {}
    used_hex = set()

    for color in colors:

        family = color["family"]

        if color["hex"] in used_hex:
            continue

        if family_counts.get(family, 0) >= 2:
            continue

        selected.append(color)

        used_hex.add(color["hex"])

        family_counts[family] = (
            family_counts.get(family, 0) + 1
        )

        if len(selected) >= limit:
            break

    return selected


def generate_palettes(analysis):

    ranked = []

    for color in build_color_library():

        item = dict(color)

        item["style_score"] = rank_color(
            color, analysis
        )

        ranked.append(item)

    ranked.sort(
        key=lambda item: item["style_score"],
        reverse=True
    )

    palettes = {}

    for category, rule in CATEGORY_RULES.items():

        families, min_l, max_l, min_c, max_c, limit = rule

        candidates = [
            color for color in ranked
            if (
                families is None
                or color["family"] in families
            )
            and min_l <= color["lightness"] <= max_l
            and min_c <= color["chroma"] <= max_c
        ]

        palettes[category] = select_diverse_colors(
            candidates, limit
        )

    return palettes


def analyze_personal_colors(file):

    analysis = analyze_face(file)

    seasons = rank_seasons(analysis)

    palettes = generate_palettes(analysis)

    unique_colors = {
        color["hex"]: color
        for palette in palettes.values()
        for color in palette
    }

    return {
        "analysis": analysis,

        "personal_profile": {
            "skin_tone": analysis["estimated_skin_tone"],
            "undertone": "uncertain",
            "suggested_season": seasons[0]["name"],
            "alternative_seasons": seasons[1:],
            "classification_type": "heuristic styling suggestion",
        },

        "palettes": palettes,

        "recommended_colors": palettes["signature_colors"],

        "total_palette_categories": len(palettes),

        "total_palette_entries": sum(
            len(palette)
            for palette in palettes.values()
        ),

        "total_unique_colors": len(unique_colors),

        "master_library_size": len(
            build_color_library()
        ),

        "notice": (
            "These are photo-based styling suggestions, "
            "not a definitive seasonal color diagnosis. "
            "Scores are ranking values, not AI confidence "
            "percentages."
        ),
    }
