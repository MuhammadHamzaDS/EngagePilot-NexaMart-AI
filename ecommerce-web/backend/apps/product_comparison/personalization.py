from decimal import Decimal

from apps.fashion_profile.models import FashionProfile

from apps.size_finder.services import find_product_size

from apps.fabric_intelligence.weather import (
    get_live_weather,
    manual_weather,
    WeatherUnavailable,
)

from .services import load_comparison_products
from .engine import compare_products, money


def require_customer(user):

    if (
        not user
        or not user.is_authenticated
        or user.role != "CUSTOMER"
    ):
        raise ValueError("Customer authentication required.")


def get_comparison_preferences(user, use_profile=False):

    require_customer(user)

    if not isinstance(use_profile, bool):
        raise ValueError("Invalid profile option.")

    if not use_profile:
        return {}

    profile = FashionProfile.objects.filter(
        user=user,
        personalization_enabled=True,
    ).first()

    if not profile:
        return {}

    return {
        "minimum_budget": profile.minimum_budget,
        "maximum_budget": profile.maximum_budget,
        "favorite_fabrics": profile.favorite_fabrics,
        "favorite_colors": profile.favorite_colors,
        "preferred_fit": profile.preferred_fit,
        "preferred_clothing": profile.preferred_clothing,
        "preferred_collection": profile.preferred_collection,
        "preferred_size": profile.preferred_size,
    }


def resolve_comparison_weather(
    *,
    city="",
    temperature=None,
):

    if temperature is not None:

        weather = manual_weather(temperature)

        return {
            "weather": weather,
            "temperature": weather["temperature"],
            "warning": None,
        }

    if not city:

        return {
            "weather": None,
            "temperature": None,
            "warning": None,
        }

    try:

        weather = get_live_weather(city)

        effective = weather.get("feels_like")

        if effective is None or not -50 <= effective <= 60:
            effective = weather["temperature"]

        return {
            "weather": weather,
            "temperature": effective,
            "warning": None,
        }

    except WeatherUnavailable:

        return {
            "weather": None,
            "temperature": None,
            "warning": (
                "Weather unavailable. Comparison excludes "
                "weather-based scoring."
            ),
        }


def enrich_size_information(
    *,
    user,
    product,
    preferences,
    measurements=None,
    unit="cm",
    use_profile=False,
):

    size_result = find_product_size(
        user=user,
        product_slug=product["slug"],
        measurements=measurements or {},
        unit=unit,
        use_profile=use_profile,
        preferred_fit=preferences.get("preferred_fit", ""),
    )

    recommendation = size_result["recommendation"]

    product["size_status"] = recommendation["status"]

    product["recommended_size"] = (
        recommendation.get("recommended_size")
    )

    product["alternative_sizes"] = (
        recommendation.get("alternative_sizes", [])
    )

    product["demo_size_chart"] = size_result.get(
        "demo_mode", False
    )

    product["size_notice"] = size_result.get(
        "chart_notice", ""
    )

    product["matching_size_in_stock"] = bool(
        size_result.get("available_matching_sizes")
    )

    product["available_matching_sizes"] = (
        size_result.get("available_matching_sizes", [])
    )

    product["fit_note"] = size_result.get("fit_note", "")

    product["required_measurements"] = recommendation.get(
        "required_measurements", []
    )

    product["measurement_source"] = size_result.get(
        "measurement_source", "none"
    )

    return product


def select_customer_variant(product, preferences):

    variants = product.get("variants", [])

    if not variants:
        return product

    candidates = list(variants)

    preferred_size = str(
        preferences.get("preferred_size") or ""
    ).strip().upper()

    preferred_colors = {
        str(color).strip().casefold()
        for color in preferences.get("favorite_colors", [])
    }

    matching_sizes = {
        str(size).strip().upper()
        for size in product.get("available_matching_sizes", [])
    }

    if matching_sizes and not product.get("demo_size_chart"):

        candidates = [
            variant for variant in candidates
            if variant["size"].upper() in matching_sizes
        ]

    elif preferred_size:

        matching = [
            variant for variant in candidates
            if variant["size"].upper() == preferred_size
        ]

        if matching:
            candidates = matching

    if not candidates:
        return product

    minimum = preferences.get("minimum_budget")
    maximum = preferences.get("maximum_budget")

    def budget_match(variant):

        price = money(variant["price"])

        if minimum is not None and price < money(minimum):
            return False

        if maximum is not None and price > money(maximum):
            return False

        return True

    def variant_rank(variant):

        color_match = (
            variant["color"].strip().casefold()
            in preferred_colors
        )

        size_match = (
            variant["size"].upper()
            == str(product.get("recommended_size") or "").upper()
            and not product.get("demo_size_chart")
        )

        return (
            not budget_match(variant),
            not color_match,
            not size_match,
            money(variant["price"]),
            variant["id"],
        )

    selected = sorted(
        candidates,
        key=variant_rank,
    )[0]

    product["selected_variant"] = selected

    product["catalog_minimum_price"] = product["final_price"]

    product["final_price"] = selected["price"]

    product["catalog_available_colors"] = (
        product["available_colors"]
    )

    product["available_colors"] = (
        [selected["color"]]
        if selected["color"]
        else []
    )

    return product


def personalized_comparison(
    *,
    user,
    product_ids,
    use_profile=False,
    measurements=None,
    unit="cm",
    city="",
    temperature=None,
    minimum_budget=None,
    maximum_budget=None,
):

    require_customer(user)

    preferences = get_comparison_preferences(
        user,
        use_profile=use_profile,
    )

    profile_used = bool(preferences)

    if minimum_budget is not None:
        preferences["minimum_budget"] = money(minimum_budget)

    if maximum_budget is not None:
        preferences["maximum_budget"] = money(maximum_budget)

    low = preferences.get("minimum_budget")
    high = preferences.get("maximum_budget")

    if low is not None and high is not None and low > high:
        raise ValueError("Invalid budget range.")

    products = load_comparison_products(product_ids)

    weather = resolve_comparison_weather(
        city=city,
        temperature=temperature,
    )

    enriched = []

    for product in products:

        product = enrich_size_information(
            user=user,
            product=product,
            preferences=preferences,
            measurements=measurements,
            unit=unit,
            use_profile=profile_used,
        )

        product = select_customer_variant(
            product,
            preferences,
        )

        enriched.append(product)

    result = compare_products(
        products=enriched,
        preferences=preferences,
        temperature=weather["temperature"],
    )

    for product in result["products"]:

        if "catalog_available_colors" in product:

            product["scored_colors"] = (
                product["available_colors"]
            )

            product["available_colors"] = (
                product["catalog_available_colors"]
            )

    rated = [
        product for product in result["products"]
        if product["average_rating"] is not None
        and product["review_count"] > 0
    ]

    highest_rating = max(
        (product["average_rating"] for product in rated),
        default=None,
    )

    highest_stock = max(
        product["available_stock"]
        for product in result["products"]
    )

    result["highlights"].update({

        "highest_rating": highest_rating,

        "highest_rating_ids": [
            product["id"] for product in rated
            if product["average_rating"] == highest_rating
        ],

        "highest_stock": highest_stock,

        "highest_stock_ids": [
            product["id"] for product in result["products"]
            if highest_stock > 0
            and product["available_stock"] == highest_stock
        ],
    })

    result["weather"] = weather["weather"]

    result["weather_warning"] = weather["warning"]

    result["recommendation_temperature"] = (
        weather["temperature"]
    )

    result["profile_used"] = profile_used

    result["statistics"] = {

        "total_products": len(result["products"]),

        "in_stock_products": sum(
            1 for product in result["products"]
            if product["in_stock"]
        ),

        "total_available_units": sum(
            product["available_stock"]
            for product in result["products"]
        ),

        "total_approved_reviews": sum(
            product["review_count"]
            for product in result["products"]
        ),
    }

    result["demo_size_notice"] = (
        "Demo size recommendations are illustrative "
        "and excluded from personal fit scoring."
        if any(
            product["demo_size_chart"]
            for product in result["products"]
        )
        else None
    )

    return result
