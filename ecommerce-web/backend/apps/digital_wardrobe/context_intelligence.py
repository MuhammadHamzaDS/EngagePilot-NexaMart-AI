
from apps.outfit_recommender.intelligence import (
    OCCASIONS,
    resolve_weather,
    occasion_score,
    weather_score,
)


def average(values):

    valid = [
        value
        for value in values
        if value is not None
    ]

    if not valid:
        return None

    return round(
        sum(valid) / len(valid),
        2,
    )


def weather_category(temperature):

    if temperature is None:
        return "Unknown"

    if temperature >= 38:
        return "Very Hot"

    if temperature >= 30:
        return "Hot"

    if temperature >= 22:
        return "Warm"

    if temperature >= 16:
        return "Mild"

    if temperature >= 8:
        return "Cold"

    return "Very Cold"


def weather_guidance(temperature):

    if temperature is None:

        return (
            "Weather information unavailable."
        )

    if temperature >= 38:

        return (
            "Prefer breathable, lightweight clothing "
            "such as cotton or lawn."
        )

    if temperature >= 30:

        return (
            "Choose breathable fabrics and "
            "lighter layers."
        )

    if temperature >= 22:

        return (
            "Light, comfortable clothing "
            "should suit these conditions."
        )

    if temperature >= 16:

        return (
            "Consider a light layer "
            "for cooler conditions."
        )

    if temperature >= 8:

        return (
            "Consider warm fabrics "
            "and an additional outer layer."
        )

    return (
        "Prioritize warm layers and "
        "suitable winter outerwear."
    )


def build_context(
    city=None,
    temperature=None,
    occasion=None,
):

    if occasion:

        occasion = str(
            occasion
        ).strip().casefold()

        if occasion not in OCCASIONS:

            raise ValueError(
                "Unsupported occasion."
            )

    weather = resolve_weather(
        city=city,
        temperature=temperature,
    )

    actual = weather.get("temperature")

    return {
        "occasion": occasion,
        "weather": weather,
        "temperature": actual,
        "weather_category": weather_category(actual),
        "weather_guidance": weather_guidance(actual),
    }


def item_occasion_score(item, occasion):

    if not occasion:
        return None

    tags = {
        str(value).strip().casefold()
        for value in item.get("occasions", [])
        if isinstance(value, str)
    }

    if occasion in tags:
        return 100

    score = occasion_score(
        item,
        occasion,
    )

    if tags and occasion not in tags:
        return min(score, 65)

    return score


def item_weather_score(item, temperature):

    if temperature is None:
        return None

    adapted = {
        **item,
        "role": item.get("category"),
    }

    return weather_score(
        adapted,
        temperature,
    )


def score_context(
    items,
    original,
    context,
):

    result = dict(original)

    occasion = context.get("occasion")
    temperature = context.get("temperature")

    occasion_points = average([
        item_occasion_score(
            item,
            occasion,
        )
        for item in items
    ])

    weather_points = average([
        item_weather_score(
            item,
            temperature,
        )
        for item in items
    ])

    factors = [
        (original["score"], 60),
        (occasion_points, 25),
        (weather_points, 15),
    ]

    valid = [
        (score, weight)
        for score, weight in factors
        if score is not None
    ]

    final = sum(
        score * weight
        for score, weight in valid
    ) / sum(
        weight for score, weight in valid
    )

    reasons = list(
        original.get("reasons", [])
    )

    considerations = []

    if (
        occasion_points is not None
        and occasion_points >= 75
    ):

        reasons.insert(
            0,
            f"Suitable for {occasion} styling."
        )

    if (
        weather_points is not None
        and weather_points >= 80
    ):

        reasons.insert(
            0,
            "Fabric suits the current temperature."
        )

    if (
        weather_points is not None
        and weather_points < 50
    ):

        considerations.append(
            "Some fabrics may not suit this temperature."
        )

    if (
        temperature is not None
        and temperature <= 15
        and not any(
            item["category"] == "outerwear"
            for item in items
        )
    ):

        considerations.append(
            "Consider adding a warm outer layer."
        )

    if (
        temperature is not None
        and temperature >= 35
        and any(
            item.get("season") == "WINTER"
            for item in items
        )
    ):

        considerations.append(
            "Winter clothing may feel too warm."
        )

    result["base_style_score"] = original["score"]

    result["occasion_score"] = occasion_points
    result["weather_score"] = weather_points

    result["score"] = round(
        min(100, max(0, final)),
        2,
    )

    result["reasons"] = list(
        dict.fromkeys(reasons)
    )[:8]

    result["considerations"] = considerations

    return result
