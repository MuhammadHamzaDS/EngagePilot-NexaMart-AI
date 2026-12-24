from decimal import Decimal, InvalidOperation

from apps.fabric_intelligence.engine import (
    get_fabric,
    temperature_category,
)


WEIGHTS = {
    "budget": 20,
    "size": 25,
    "fabric": 15,
    "weather": 15,
    "fit": 10,
    "color": 10,
    "clothing_type": 5,
}


def money(value):

    try:
        result = Decimal(str(value))
    except (ValueError, InvalidOperation):
        raise ValueError("Invalid price.")

    if not result.is_finite() or result < 0:
        raise ValueError("Invalid price.")

    return result


def normalize(value):
    return str(value or "").strip().casefold()


def price_information(product):

    original = money(product["price"])

    final = money(
        product.get("final_price")
        if product.get("final_price") is not None
        else original
    )

    savings = max(
        Decimal("0"),
        original - final,
    )

    percentage = (
        round(
            float(savings / original * 100),
            2,
        )
        if original > 0
        else 0
    )

    return {
        "original_price": str(original),
        "final_price": str(final),
        "savings": str(savings),
        "discount_percentage": percentage,
    }


def score_product(
    *,
    product,
    preferences=None,
    temperature=None,
):

    preferences = preferences or {}

    earned = 0
    possible = 0

    breakdown = {}
    strengths = []
    considerations = []

    def evaluate(key, matched, positive, negative):

        nonlocal earned, possible

        weight = WEIGHTS[key]

        possible += weight

        if matched:
            earned += weight
            strengths.append(positive)
        else:
            considerations.append(negative)

        breakdown[key] = {
            "matched": bool(matched),
            "earned": weight if matched else 0,
            "maximum": weight,
        }

    price = money(
        product.get("final_price")
        if product.get("final_price") is not None
        else product["price"]
    )

    minimum = preferences.get("minimum_budget")
    maximum = preferences.get("maximum_budget")

    if minimum is not None or maximum is not None:

        low = money(minimum) if minimum is not None else None
        high = money(maximum) if maximum is not None else None

        if low is not None and high is not None and low > high:
            raise ValueError("Invalid budget range.")

        matches = (
            (low is None or price >= low)
            and (high is None or price <= high)
        )

        evaluate(
            "budget",
            matches,
            "Within your preferred budget",
            "Outside your preferred budget",
        )

    size_status = product.get("size_status")

    if size_status in (
        "recommended",
        "outside_chart",
    ) and not product.get("demo_size_chart", False):

        size_match = (
            size_status == "recommended"
            and product.get("matching_size_in_stock") is True
        )

        evaluate(
            "size",
            size_match,
            "A matching size is available",
            "No matching size is currently available",
        )

    favorite_fabrics = {
        normalize(item)
        for item in preferences.get("favorite_fabrics", [])
        if normalize(item)
    }

    fabric = normalize(product.get("fabric"))

    if favorite_fabrics and fabric:

        evaluate(
            "fabric",
            fabric in favorite_fabrics,
            "Matches your favorite fabric",
            "Different from your favorite fabrics",
        )

    fabric_info = get_fabric(product.get("fabric", ""))

    if temperature is not None and fabric_info:

        weather = temperature_category(temperature)

        evaluate(
            "weather",
            weather in fabric_info["temperature_preference"],
            "Suitable for the selected temperature",
            "Other fabrics may be more comfortable in this weather",
        )

    preferred_fit = normalize(
        preferences.get("preferred_fit")
    )

    product_fit = normalize(
        product.get("fit")
    )

    if preferred_fit and product_fit:

        evaluate(
            "fit",
            preferred_fit == product_fit,
            "Matches your preferred fit",
            "Different from your preferred fit",
        )

    favorites = {
        normalize(item)
        for item in preferences.get("favorite_colors", [])
        if normalize(item)
    }

    available_colors = {
        normalize(item)
        for item in product.get("available_colors", [])
        if normalize(item)
    }

    if favorites and available_colors:

        evaluate(
            "color",
            bool(favorites & available_colors),
            "Available in a favorite color",
            "Favorite colors are not currently available",
        )

    preferred_clothing = normalize(
        preferences.get("preferred_clothing")
    )

    clothing = normalize(
        product.get("clothing_type")
    )

    if preferred_clothing not in ("", "both") and clothing:

        evaluate(
            "clothing_type",
            preferred_clothing == clothing,
            "Matches your preferred clothing style",
            "Different from your preferred clothing style",
        )

    stock = int(product.get("available_stock") or 0)

    if stock <= 0:
        considerations.append("Currently out of stock")

    score = (
        round(earned / possible * 100, 1)
        if possible else None
    )

    eligible = stock > 0

    if not product.get("demo_size_chart", False):

        if size_status == "outside_chart":
            eligible = False

        if (
            size_status == "recommended"
            and product.get("matching_size_in_stock") is False
        ):
            eligible = False

    return {
        "match_score": score,
        "earned_points": earned,
        "possible_points": possible,
        "coverage_percentage": possible,
        "eligible": eligible,
        "strengths": strengths,
        "considerations": considerations,
        "breakdown": breakdown,
        "method": "Rule-based preference matching",
    }


def compare_products(
    *,
    products,
    preferences=None,
    temperature=None,
):

    if not isinstance(products, list):
        raise ValueError("Products must be a list.")

    if not 2 <= len(products) <= 4:
        raise ValueError("Select between 2 and 4 products.")

    ids = [product["id"] for product in products]

    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate products are not allowed.")

    results = []

    for product in products:

        pricing = price_information(product)

        evaluation = score_product(
            product=product,
            preferences=preferences,
            temperature=temperature,
        )

        results.append({
            **product,
            "pricing": pricing,
            "evaluation": evaluation,
        })

    available = [
        item for item in results
        if int(item.get("available_stock") or 0) > 0
    ]

    lowest_price = None
    lowest_price_ids = []

    if available:

        lowest_price = min(
            money(item["pricing"]["final_price"])
            for item in available
        )

        lowest_price_ids = [
            item["id"]
            for item in available
            if money(item["pricing"]["final_price"]) == lowest_price
        ]

    highest_discount = max(
        item["pricing"]["discount_percentage"]
        for item in results
    )

    discount_ids = [
        item["id"]
        for item in results
        if highest_discount > 0
        and item["pricing"]["discount_percentage"] == highest_discount
    ]

    eligible = [
        item for item in results
        if item["evaluation"]["eligible"]
        and item["evaluation"]["match_score"] is not None
        and item["evaluation"]["earned_points"] > 0
    ]

    eligible.sort(
        key=lambda item: (
            -item["evaluation"]["earned_points"],
            -item["evaluation"]["match_score"],
            money(item["pricing"]["final_price"]),
            item["id"],
        )
    )

    best = eligible[0] if eligible else None

    return {
        "success": True,
        "product_count": len(results),
        "products": results,

        "highlights": {
            "best_match_id": best["id"] if best else None,
            "best_match_reasons": (
                best["evaluation"]["strengths"]
                if best else []
            ),
            "lowest_price": (
                str(lowest_price)
                if lowest_price is not None
                else None
            ),
            "lowest_price_ids": lowest_price_ids,
            "highest_discount_percentage": highest_discount,
            "highest_discount_ids": discount_ids,
        },

        "weights": WEIGHTS,

        "ranking_method": (
            "Available matching points, then normalized "
            "match score, then lower price."
        ),

        "notice": (
            "Matching scores reflect available preferences "
            "and product information. They are not probabilities."
        ),
    }
