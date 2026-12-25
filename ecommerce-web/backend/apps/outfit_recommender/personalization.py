
import re


def normalize(value):
    return re.sub(
        r"[\s_-]+",
        " ",
        str(value or "").strip().casefold(),
    )


def normalize_list(values):

    if not isinstance(values, (list, tuple)):
        return set()

    result = set()

    for item in values:

        if isinstance(item, dict):
            item = (
                item.get("name")
                or item.get("color")
                or item.get("value")
                or item.get("hex")
            )

        if isinstance(item, str):
            value = normalize(item)

            if value:
                result.add(value)

    return result


def load_preferences(user, use_profile=False):

    if not use_profile:
        return {}

    if (
        user is None
        or not getattr(user, "is_authenticated", False)
        or str(getattr(user, "role", "")).upper()
        != "CUSTOMER"
    ):
        raise PermissionError(
            "Authenticated customer account required."
        )

    from apps.fashion_profile.models import FashionProfile

    profile = FashionProfile.objects.filter(
        user=user,
        personalization_enabled=True,
    ).first()

    if not profile:
        return {}

    return {
        "favorite_colors": normalize_list(
            profile.favorite_colors
        ),

        "favorite_fabrics": normalize_list(
            profile.favorite_fabrics
        ),

        "preferred_occasions": normalize_list(
            profile.preferred_occasions
        ),

        "preferred_collection": normalize(
            profile.preferred_collection
        ),

        "preferred_clothing": normalize(
            profile.preferred_clothing
        ),

        "preferred_fit": normalize(
            profile.preferred_fit
        ),

        "preferred_size": normalize(
            profile.preferred_size
        ),

        "minimum_budget": profile.minimum_budget,

        "maximum_budget": profile.maximum_budget,

        "recommended_colors": (
            normalize_list(profile.recommended_colors)
            if profile.color_profile_consent
            else set()
        ),

        "color_consent": bool(
            profile.color_profile_consent
        ),
    }


def resolve_budget(
    preferences,
    minimum_budget=None,
    maximum_budget=None,
):

    if minimum_budget is not None or maximum_budget is not None:
        return minimum_budget, maximum_budget

    return (
        preferences.get("minimum_budget"),
        preferences.get("maximum_budget"),
    )


def resolve_occasion(
    preferences,
    occasion,
    supported,
):

    if occasion:
        return occasion

    values = sorted(
        preferences.get(
            "preferred_occasions",
            set(),
        )
    )

    valid = [
        value
        for value in values
        if value in supported
    ]

    if len(valid) == 1:
        return valid[0]

    return None


def personalize_candidate(item, preferences):

    candidate = dict(item)

    candidate["reasons"] = list(
        item.get("reasons", [])
    )

    candidate["considerations"] = list(
        item.get("considerations", [])
    )

    candidate["personalization_score"] = None
    candidate["profile_factors"] = []
    candidate["preferred_size_available"] = None

    if not preferences:
        return candidate

    earned = 0
    possible = 0

    color = normalize(
        item.get("recommended_color")
    )

    color_codes = {
        normalize(option.get("color_code"))
        for option in item.get("matching_options", [])
        if option.get("color_code")
    }

    color_values = color_codes | ({color} if color else set())

    fabric = normalize(item.get("fabric"))
    fit = normalize(item.get("fit"))
    style = normalize(item.get("clothing_type"))

    def factor(name, matched, weight, reason):

        nonlocal earned, possible

        possible += weight

        if matched:
            earned += weight
            candidate["reasons"].append(reason)

        candidate["profile_factors"].append({
            "factor": name,
            "matched": bool(matched),
            "weight": weight,
        })

    favorite_colors = preferences.get(
        "favorite_colors",
        set(),
    )

    if favorite_colors and color_values:

        factor(
            "favorite_color",
            bool(color_values & favorite_colors),
            25,
            "Matches one of your favorite colors.",
        )

    palette = preferences.get(
        "recommended_colors",
        set(),
    )

    if (
        preferences.get("color_consent")
        and palette
        and color_values
    ):

        factor(
            "personal_palette",
            bool(color_values & palette),
            20,
            "Matches your saved Color Advisor palette.",
        )

    favorite_fabrics = preferences.get(
        "favorite_fabrics",
        set(),
    )

    if (
        favorite_fabrics
        and fabric
        and item.get("role") in (
            "top",
            "bottom",
            "full_outfit",
            "outerwear",
            "scarf",
        )
    ):

        factor(
            "favorite_fabric",
            fabric in favorite_fabrics,
            15,
            "Matches your preferred fabric.",
        )

    preferred_clothing = preferences.get(
        "preferred_clothing"
    )

    if (
        preferred_clothing in ("eastern", "western")
        and style in ("eastern", "western")
    ):

        factor(
            "clothing_style",
            preferred_clothing == style,
            15,
            "Matches your preferred clothing style.",
        )

    preferred_fit = preferences.get(
        "preferred_fit"
    )

    if preferred_fit and fit:

        factor(
            "preferred_fit",
            preferred_fit == fit,
            10,
            "Matches your preferred fit.",
        )

    preferred_size = preferences.get(
        "preferred_size"
    )

    if (
        preferred_size
        and item.get("role") in (
            "top",
            "bottom",
            "outerwear",
            "full_outfit",
        )
    ):

        sizes = {
            normalize(option.get("size"))
            for option in item.get(
                "matching_options", []
            )
            if (
                option.get("size")
                and option.get("stock", 0) > 0
            )
        }

        if sizes:

            available = preferred_size in sizes

            candidate[
                "preferred_size_available"
            ] = available

            factor(
                "preferred_size",
                available,
                15,
                "Your preferred size is available.",
            )

            if not available:
                candidate["considerations"].append(
                    "Your preferred size is unavailable. "
                    "Check alternative sizes."
                )

    if possible:

        personal = round(
            earned / possible * 100,
            2,
        )

        candidate["personalization_score"] = personal

        candidate["original_intelligence_score"] = (
            item["intelligence_score"]
        )

        influence = min(
            0.30,
            possible / 100 * 0.30,
        )

        candidate["intelligence_score"] = round(
            item["intelligence_score"] * (1 - influence)
            + personal * influence,
            2,
        )

    return candidate


def personalize_groups(groups, preferences):

    if not preferences:
        return groups

    result = {}

    for role, items in groups.items():

        ranked = [
            personalize_candidate(
                item,
                preferences,
            )
            for item in items
        ]

        result[role] = sorted(
            ranked,
            key=lambda item: (
                -item["intelligence_score"],
                float(item["price"]),
                item["id"],
            ),
        )

    return result
