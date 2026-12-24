from decimal import Decimal, InvalidOperation

from django.db.models import Q

from apps.products.models import Product
from apps.fashion_profile.models import FashionProfile

from .engine import recommend_fabrics, get_fabric


def customer_preferences(user):

    if (
        not user
        or not user.is_authenticated
        or user.role != "CUSTOMER"
    ):
        raise ValueError("Customer authentication required.")

    profile = FashionProfile.objects.filter(
        user=user,
        personalization_enabled=True,
    ).first()

    if not profile:
        return {}

    return {
        "favorite_fabrics": profile.favorite_fabrics,
        "preferred_occasions": profile.preferred_occasions,
        "collection": profile.preferred_collection,
        "clothing_type": profile.preferred_clothing,
        "preferred_fit": profile.preferred_fit,
        "minimum_budget": profile.minimum_budget,
        "maximum_budget": profile.maximum_budget,
    }


def normalize_budget(value):

    if value is None or value == "":
        return None

    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise ValueError("Invalid budget.")

    if (
        not number.is_finite()
        or number < 0
        or number > Decimal("9999999999.99")
    ):
        raise ValueError("Invalid budget.")

    return number


def product_inventory(product):

    variants = list(product.variants.all())

    if variants:

        available = [
            variant
            for variant in variants
            if variant.is_active and variant.stock > 0
        ]

        return {
            "has_variants": True,

            "stock": sum(
                variant.stock for variant in available
            ),

            "available_variants": [
                {
                    "id": variant.pk,
                    "sku": variant.sku,
                    "stock": variant.stock,
                    "price": str(variant.final_price),
                }
                for variant in available
            ],
        }

    return {
        "has_variants": False,
        "stock": product.stock,
        "available_variants": [],
    }


def matching_products(
    *,
    recommendations,
    collection="",
    clothing_type="",
    preferred_fit="",
    minimum_budget=None,
    maximum_budget=None,
    limit=12,
):

    if not isinstance(limit, int) or not 1 <= limit <= 50:
        raise ValueError("Invalid product limit.")

    minimum_budget = normalize_budget(minimum_budget)
    maximum_budget = normalize_budget(maximum_budget)

    if (
        minimum_budget is not None
        and maximum_budget is not None
        and minimum_budget > maximum_budget
    ):
        raise ValueError("Minimum budget exceeds maximum budget.")

    collection = str(collection or "").strip().upper()

    clothing_type = str(
        clothing_type or ""
    ).strip().upper()

    preferred_fit = str(
        preferred_fit or ""
    ).strip().upper()

    if collection and collection not in Product.Gender.values:
        raise ValueError("Invalid clothing collection.")

    if clothing_type not in (
        "", "BOTH", "EASTERN", "WESTERN", "OTHER"
    ):
        raise ValueError("Invalid clothing type.")

    if preferred_fit and preferred_fit not in Product.Fit.values:
        raise ValueError("Invalid fit preference.")

    ranking = {
        item["name"].casefold(): item
        for item in recommendations
    }

    if not ranking:
        return []

    fabric_query = Q()

    for item in recommendations:
        fabric_query |= Q(fabric__iexact=item["name"])

    products = Product.objects.filter(
        fabric_query,
        is_active=True,
        category__is_active=True,
        gender__in=Product.Gender.values,
    ).prefetch_related(
        "images",
        "variants",
    )

    if collection:

        if collection == "KIDS":
            products = products.filter(gender="KIDS")

        elif collection == "UNISEX":
            products = products.filter(gender="UNISEX")

        else:
            products = products.filter(
                Q(gender=collection)
                | Q(gender="UNISEX")
            )

    if clothing_type and clothing_type != "BOTH":
        products = products.filter(
            clothing_type=clothing_type
        )

    def within_budget(price):

        if minimum_budget is not None and price < minimum_budget:
            return False

        if maximum_budget is not None and price > maximum_budget:
            return False

        return True

    results = []

    for product in products:

        matched = ranking.get(
            product.fabric.strip().casefold()
        )

        if not matched:
            continue

        inventory = product_inventory(product)

        if inventory["stock"] <= 0:
            continue

        if inventory["has_variants"]:

            eligible = [
                item
                for item in inventory["available_variants"]
                if within_budget(Decimal(item["price"]))
            ]

            if not eligible:
                continue

            price = min(
                Decimal(item["price"])
                for item in eligible
            )

            available_stock = sum(
                item["stock"] for item in eligible
            )

        else:

            eligible = []
            price = product.final_price
            available_stock = product.stock

            if not within_budget(price):
                continue

        images = list(product.images.all())

        image = next(
            (
                item for item in images
                if item.is_primary
            ),
            images[0] if images else None,
        )

        score = matched["ranking_score"]

        reasons = list(matched["reasons"])

        if preferred_fit and product.fit == preferred_fit:
            score += 2
            reasons.append("Matches your preferred fit")

        if minimum_budget is not None or maximum_budget is not None:
            reasons.append("Within your selected budget")

        results.append({
            "id": product.pk,
            "name": product.name,
            "slug": product.slug,
            "sku": product.sku,
            "gender": product.gender,
            "fabric": product.fabric,
            "fit": product.fit,
            "season": product.season,
            "clothing_type": product.clothing_type,
            "care_instructions": product.care_instructions,
            "price": str(price),
            "currency": "PKR",
            "available_stock": available_stock,
            "in_stock": True,
            "has_variants": inventory["has_variants"],
            "available_variants": eligible,
            "image": (
                image.image.url
                if image and image.image
                else None
            ),
            "ranking_score": score,
            "match_reasons": reasons,
        })

    results.sort(
        key=lambda item: (
            -item["ranking_score"],
            Decimal(item["price"]),
            item["name"],
        )
    )

    return results[:limit]


def personalized_fabric_recommendations(
    *,
    user,
    use_profile=False,
    temperature=None,
    season="",
    occasion="",
    collection="",
    clothing_type="",
    preferred_fit="",
    minimum_budget=None,
    maximum_budget=None,
    fabric="",
):

    if (
        not user
        or not user.is_authenticated
        or user.role != "CUSTOMER"
    ):
        raise ValueError("Customer authentication required.")

    if not isinstance(use_profile, bool):
        raise ValueError("Invalid profile selection.")

    preferences = (
        customer_preferences(user)
        if use_profile else {}
    )

    favorites = preferences.get("favorite_fabrics", [])

    collection = (
        collection
        or preferences.get("collection", "")
    )

    clothing_type = (
        clothing_type
        or preferences.get("clothing_type", "")
    )

    preferred_fit = (
        preferred_fit
        or preferences.get("preferred_fit", "")
    )

    if not occasion and preferences.get("preferred_occasions"):
        occasion = preferences["preferred_occasions"][0]

    if minimum_budget is None:
        minimum_budget = preferences.get("minimum_budget")

    if maximum_budget is None:
        maximum_budget = preferences.get("maximum_budget")

    result = recommend_fabrics(
        temperature=temperature,
        season=season,
        occasion=occasion,
        favorites=favorites,
        limit=20,
    )

    recommendations = result["recommendations"]

    if fabric:

        selected = get_fabric(fabric)

        if not selected:
            raise ValueError("Unknown fabric.")

        existing = next(
            (
                item for item in recommendations
                if item["name"] == selected["name"]
            ),
            None,
        )

        recommendations = [
            existing or {
                **selected,
                "ranking_score": 0,
                "reasons": ["Selected by you"],
            }
        ]

    products = matching_products(
        recommendations=recommendations,
        collection=collection,
        clothing_type=clothing_type,
        preferred_fit=preferred_fit,
        minimum_budget=minimum_budget,
        maximum_budget=maximum_budget,
    )

    return {
        "success": True,
        "profile_used": bool(preferences),
        "temperature": temperature,
        "temperature_category": result["temperature_category"],
        "occasion": occasion,
        "season": season,
        "collection": collection,
        "clothing_type": clothing_type,
        "recommended_fabrics": recommendations,
        "products": products,
        "statistics": {
            "recommended_fabrics": len(recommendations),
            "matched_products": len(products),
            "available_units": sum(
                product["available_stock"]
                for product in products
            ),
        },
        "method": result["method"],
        "notice": result["notice"],
    }
