from .personalization import (
    load_preferences,
    resolve_budget,
    resolve_occasion,
    personalize_groups,
)


from decimal import Decimal, InvalidOperation
from itertools import product as combinations
import math
import re

from .engine import (
    catalog_queryset,
    product_snapshot,
    evaluate_candidate,
)

from apps.fabric_intelligence.weather import get_live_weather


OCCASIONS = {
    "casual": (
        "jeans", "sneakers", "t-shirt",
        "hoodie", "slides", "sandals",
    ),
    "office": (
        "formal", "shirt", "trousers",
        "loafers", "watch", "belt",
    ),
    "wedding": (
        "festive", "embroidered", "gold",
        "khussa", "waistcoat", "earrings",
        "chiffon", "handbag",
    ),
    "eid": (
        "kurta", "shalwar", "khussa",
        "peshawari", "waistcoat", "festive",
        "embroidered", "dupatta", "sandals",
    ),
    "party": (
        "festive", "luxury", "gold",
        "handbag", "dress", "earrings",
    ),
    "formal": (
        "formal", "leather", "loafers",
        "trousers", "watch", "waistcoat",
    ),
    "everyday": (
        "cotton", "jeans", "t-shirt",
        "sandals", "kurta", "shalwar",
    ),
    "traditional": (
        "kurta", "shalwar", "peshawari",
        "dupatta", "khussa", "waistcoat",
    ),
}


CORE_GROUPS = {
    "top": [
        ("bottom", "footwear"),
    ],
    "bottom": [
        ("top", "footwear"),
    ],
    "full_outfit": [
        ("footwear",),
    ],
    "footwear": [
        ("top", "bottom"),
        ("full_outfit",),
    ],
    "outerwear": [
        ("top", "bottom", "footwear"),
    ],
    "accessory": [
        ("top", "bottom", "footwear"),
        ("full_outfit", "footwear"),
    ],
    "bag": [
        ("top", "bottom", "footwear"),
        ("full_outfit", "footwear"),
    ],
    "scarf": [
        ("full_outfit", "footwear"),
        ("top", "bottom", "footwear"),
    ],
}


def parse_money(value):

    if isinstance(value, bool):
        raise ValueError("Invalid budget.")

    try:
        amount = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError("Invalid budget.")

    if (
        not amount.is_finite()
        or amount < 0
        or amount > Decimal("9999999999.99")
        or amount.as_tuple().exponent < -2
    ):
        raise ValueError("Invalid budget.")

    return amount.quantize(Decimal("0.01"))


def temperature_value(value):

    if isinstance(value, bool):
        raise ValueError("Invalid temperature.")

    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError("Invalid temperature.")

    if not math.isfinite(number) or not -50 <= number <= 60:
        raise ValueError(
            "Temperature must be between -50 and 60 C."
        )

    return number


def resolve_weather(city=None, temperature=None):

    if temperature is not None:

        return {
            "mode": "manual",
            "temperature": temperature_value(temperature),
            "city": None,
            "warning": None,
        }

    if not city:

        return {
            "mode": "unavailable",
            "temperature": None,
            "city": None,
            "warning": None,
        }

    if not isinstance(city, str) or len(city) > 100:
        raise ValueError("Invalid city.")

    try:

        data = get_live_weather(city.strip())

        if not isinstance(data, dict):
            raise ValueError("Unexpected weather response.")

        actual = data.get("temperature")

        if actual is None:
            actual = data.get("temperature_c")

        actual = temperature_value(actual)

        return {
            "mode": "live",
            "city": data.get("city", city),
            "temperature": actual,
            "humidity": data.get("humidity"),
            "condition": data.get("condition"),
            "source": data.get("source", "Open-Meteo"),
            "warning": None,
        }

    except Exception:

        return {
            "mode": "unavailable",
            "temperature": None,
            "city": city,
            "warning": (
                "Live weather is unavailable. "
                "Enter a manual temperature."
            ),
        }


def occasion_score(item, occasion):

    if not occasion:
        return None

    if occasion not in OCCASIONS:
        raise ValueError("Unsupported occasion.")

    text = " ".join([
        str(item.get("name") or ""),
        str(item.get("fabric") or ""),
    ]).casefold()

    keywords = OCCASIONS[occasion]

    matches = sum(
        bool(re.search(
            r"\b" + re.escape(word) + r"\b",
            text,
        ))
        for word in keywords
    )

    if matches >= 2:
        return 100

    if matches == 1:
        return 90

    if (
        occasion in ("eid", "traditional")
        and item.get("clothing_type") == "EASTERN"
    ):
        return 75

    return 50


def weather_score(item, temperature):

    if temperature is None:
        return None

    role = item.get("role")

    if role not in (
        "top",
        "bottom",
        "full_outfit",
        "outerwear",
        "scarf",
    ):
        return None

    fabric = str(
        item.get("fabric") or ""
    ).strip().casefold()

    season = str(
        item.get("season") or ""
    ).upper()

    summer = {
        "cotton", "lawn", "linen",
        "chiffon", "cambric",
    }

    winter = {
        "wool", "fleece", "velvet",
        "khaddar", "cashmere",
    }

    if temperature >= 30:

        if season == "WINTER":
            return 15

        if fabric in summer:
            return 95

        if fabric in winter:
            return 20

        if season == "SUMMER":
            return 90

    elif temperature <= 15:

        if season == "SUMMER":
            return 25

        if fabric in winter:
            return 95

        if season == "WINTER":
            return 95

        if fabric in summer:
            return 45

    else:

        if fabric in summer:
            return 85

        if fabric in winter:
            return 65

    if season == "ALL_SEASON":
        return 70

    return None


def weighted_score(compatibility, occasion, weather):

    values = [
        (compatibility, 60),
        (occasion, 25),
        (weather, 15),
    ]

    valid = [
        (value, weight)
        for value, weight in values
        if value is not None
    ]

    if not valid:
        return None

    return round(
        sum(value * weight for value, weight in valid)
        / sum(weight for value, weight in valid),
        2,
    )


def selected_option(item, variant_id=None):

    options = item["options"]

    if variant_id is not None:

        for option in options:

            if option["variant_id"] == variant_id:
                return option

        raise ValueError(
            "Selected variant is unavailable."
        )

    combinations = {
        (
            option.get("color"),
            option.get("color_code"),
            option["price"],
        )
        for option in options
    }

    if len(combinations) > 1:
        raise ValueError(
            "Select an exact base product variant."
        )

    return options[0]


def enrich_candidate(
    item,
    occasion,
    temperature,
):

    item = dict(item)

    occasion_points = occasion_score(
        item,
        occasion,
    )

    weather_points = weather_score(
        item,
        temperature,
    )

    item["occasion_score"] = occasion_points
    item["weather_score"] = weather_points

    item["intelligence_score"] = weighted_score(
        item["match_score"],
        occasion_points,
        weather_points,
    )

    item["reasons"] = list(
        item.get("reasons", [])
    )

    if occasion_points is not None and occasion_points >= 75:
        item["reasons"].append(
            f"Suitable for {occasion} styling."
        )

    if weather_points is not None and weather_points >= 80:
        item["reasons"].append(
            "Fabric suits the selected temperature."
        )

    return item


def candidate_groups(
    base,
    base_option,
    catalog,
    occasion,
    temperature,
):

    groups = {}

    for item in catalog:

        if item is None:
            continue

        if item["id"] == base["id"]:
            continue

        # Avoid using legacy products with incomplete
        # classification in personalized outfit totals.
        if not item.get("gender"):
            continue

        option_groups = {}

        for option in item["options"]:

            key = (
                option.get("color"),
                option.get("color_code"),
                str(option["price"]),
            )

            option_groups.setdefault(
                key, []
            ).append(option)

        for options in option_groups.values():

            candidate = {
                **item,
                "options": options,
                "stock": sum(
                    option["stock"] for option in options
                ),
            }

            match = evaluate_candidate(
                base,
                candidate,
                base_option,
            )

            if not match:
                continue

            match["price"] = str(
                parse_money(options[0]["price"])
            )

            match = enrich_candidate(
                match,
                occasion,
                temperature,
            )

            groups.setdefault(
                match["role"], []
            ).append(match)

    for role in groups:

        groups[role].sort(
            key=lambda item: (
                -item["intelligence_score"],
                parse_money(item["price"]),
                item["id"],
            )
        )

    return groups


def build_looks(
    base,
    base_option,
    groups,
    maximum_budget=None,
    minimum_budget=None,
    limit=3,
):

    from heapq import nsmallest

    maximum = (
        parse_money(maximum_budget)
        if maximum_budget is not None
        else None
    )

    minimum = (
        parse_money(minimum_budget)
        if minimum_budget is not None
        else Decimal("0.00")
    )

    if maximum is not None and minimum > maximum:
        raise ValueError(
            "Minimum budget exceeds maximum budget."
        )

    base_price = parse_money(
        base_option["price"]
    )

    templates = CORE_GROUPS.get(
        base["role"], []
    )

    def valid_looks():

        for roles in templates:

            if any(not groups.get(role) for role in roles):
                continue

            choices = [
                groups[role]
                for role in roles
            ]

            for combination in combinations(*choices):

                ids = [
                    item["id"]
                    for item in combination
                ]

                if len(ids) != len(set(ids)):
                    continue

                if base["id"] in ids:
                    continue

                genders = {
                    item.get("gender")
                    for item in [base, *combination]
                    if item.get("gender") in (
                        "MEN", "WOMEN", "KIDS"
                    )
                }

                if len(genders) > 1:
                    continue

                total = base_price + sum(
                    (
                        parse_money(item["price"])
                        for item in combination
                    ),
                    Decimal("0.00"),
                )

                if maximum is not None and total > maximum:
                    continue

                if total < minimum:
                    continue

                score = round(
                    sum(
                        item["intelligence_score"]
                        for item in combination
                    ) / len(combination),
                    2,
                )

                yield {
                    "items": list(combination),
                    "base_price": str(base_price),
                    "total_price": str(total),
                    "remaining_budget": (
                        str(maximum - total)
                        if maximum is not None
                        else None
                    ),
                    "score": score,
                    "complete": True,
                    "required_roles": list(roles),
                    "currency": "PKR",
                }

    return nsmallest(
        max(1, min(int(limit), 5)),
        valid_looks(),
        key=lambda look: (
            -look["score"],
            parse_money(look["total_price"]),
            tuple(item["id"] for item in look["items"]),
        ),
    )


def generate_smart_outfits(
    product_id,
    variant_id=None,
    occasion=None,
    maximum_budget=None,
    minimum_budget=None,
    city=None,
    temperature=None,
    limit=3,
    user=None,
    use_profile=False,
):

    preferences = load_preferences(
        user,
        use_profile=use_profile,
    )

    minimum_budget, maximum_budget = resolve_budget(
        preferences,
        minimum_budget=minimum_budget,
        maximum_budget=maximum_budget,
    )

    occasion = resolve_occasion(
        preferences,
        occasion,
        OCCASIONS,
    )

    if occasion:

        if not isinstance(occasion, str):
            raise ValueError("Invalid occasion.")

        occasion = occasion.strip().casefold()

        if occasion not in OCCASIONS:
            raise ValueError("Unsupported occasion.")

    queryset = catalog_queryset()

    product = queryset.filter(
        pk=product_id
    ).first()

    if product is None:
        raise ValueError("Fashion product not found.")

    base = product_snapshot(product)

    if not base:
        raise ValueError(
            "Base product is unavailable."
        )

    base_option = selected_option(
        base,
        variant_id,
    )

    weather = resolve_weather(
        city=city,
        temperature=temperature,
    )

    catalog = [
        product_snapshot(item)
        for item in queryset.exclude(pk=product_id)
    ]

    groups = candidate_groups(
        base,
        base_option,
        catalog,
        occasion,
        weather["temperature"],
    )

    groups = personalize_groups(
        groups,
        preferences,
    )

    looks = build_looks(
        base,
        base_option,
        groups,
        maximum_budget=maximum_budget,
        minimum_budget=minimum_budget,
        limit=limit,
    )

    return {
        "success": True,
        "base_product": base,
        "base_variant_id": variant_id,
        "profile_used": bool(preferences),
        "profile_requested": bool(use_profile),
        "personalization_available": bool(preferences),
        "base_color": base_option.get("color"),
        "base_price": str(
            parse_money(base_option["price"])
        ),
        "occasion": occasion,
        "weather": weather,
        "total_looks": len(looks),
        "best_look": looks[0] if looks else None,
        "alternatives": looks[1:],
        "looks": looks,
        "available_groups": {
            role: items[:3]
            for role, items in groups.items()
        },
        "maximum_budget": (
            str(parse_money(maximum_budget))
            if maximum_budget is not None
            else None
        ),
        "minimum_budget": (
            str(parse_money(minimum_budget))
            if minimum_budget is not None
            else None
        ),
        "currency": "PKR",
        "message": (
            "Matching outfits found."
            if looks
            else "No complete outfit matches your current criteria."
        ),
        "notice": (
            "Outfit prices exclude shipping and taxes. "
            "Select available sizes before checkout. "
            "Recommendations use rule-based styling estimates."
        ),
    }
