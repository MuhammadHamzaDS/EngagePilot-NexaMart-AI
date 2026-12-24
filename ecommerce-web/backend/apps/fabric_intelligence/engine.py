import math

from .library import (
    FABRICS,
    FABRIC_INDEX,
    DISCLAIMER,
)


def get_fabric(name):

    if not isinstance(name, str):
        return None

    key = name.strip().casefold()

    return FABRIC_INDEX.get(key)


def temperature_category(temperature):

    if isinstance(temperature, bool):
        raise ValueError("Invalid temperature.")

    try:
        temperature = float(temperature)
    except (TypeError, ValueError):
        raise ValueError("Invalid temperature.")

    if not math.isfinite(temperature):
        raise ValueError("Invalid temperature.")

    if temperature < -50 or temperature > 60:
        raise ValueError("Temperature outside supported range.")

    if temperature < 12:
        return "COLD"

    if temperature < 20:
        return "COOL"

    if temperature < 28:
        return "MILD"

    if temperature < 35:
        return "WARM"

    return "HOT"


def compare_fabrics(first, second):

    left = get_fabric(first)
    right = get_fabric(second)

    if not left or not right:
        raise ValueError("Unknown fabric.")

    if left["name"] == right["name"]:
        raise ValueError("Choose two different fabrics.")

    return {
        "first": left,
        "second": right,

        "common_occasions": sorted(
            set(left["occasions"])
            & set(right["occasions"])
        ),

        "common_seasons": sorted(
            set(left["seasons"])
            & set(right["seasons"])
        ),

        "notice": DISCLAIMER,
    }


def recommend_fabrics(
    *,
    temperature=None,
    season="",
    occasion="",
    favorites=None,
    limit=10,
):

    season = str(season or "").strip().upper()
    occasion = str(occasion or "").strip().casefold()

    if season not in (
        "",
        "SUMMER",
        "WINTER",
        "ALL_SEASON",
    ):
        raise ValueError("Invalid season.")

    if not isinstance(limit, int) or not 1 <= limit <= 20:
        raise ValueError("Limit must be between 1 and 20.")

    weather = (
        temperature_category(temperature)
        if temperature is not None
        else None
    )

    favorite_names = {
        str(name).strip().casefold()
        for name in (favorites or [])
    }

    results = []

    for fabric in FABRICS:

        score = 0
        reasons = []

        if weather:
            if weather in fabric["temperature_preference"]:
                score += 4
                reasons.append(
                    "Matches your selected temperature"
                )

        if season:
            if season in fabric["seasons"]:
                score += 3
                reasons.append(
                    "Matches your preferred season"
                )

            elif "ALL_SEASON" in fabric["seasons"]:
                score += 1
                reasons.append(
                    "Versatile across seasons"
                )

        if occasion:
            supported = {
                item.casefold()
                for item in fabric["occasions"]
            }

            if occasion in supported:
                score += 3
                reasons.append(
                    "Suitable for your selected occasion"
                )

        if fabric["name"].casefold() in favorite_names:
            score += 2
            reasons.append(
                "Matches your favorite fabrics"
            )

        if (
            weather or season or occasion or favorite_names
        ) and score == 0:
            continue

        results.append({
            **fabric,
            "ranking_score": score,
            "reasons": reasons,
        })

    results.sort(
        key=lambda item: (
            -item["ranking_score"],
            item["name"],
        )
    )

    return {
        "temperature_category": weather,
        "recommendations": results[:limit],
        "method": "Rule-based fabric preference matching",
        "notice": DISCLAIMER,
    }
