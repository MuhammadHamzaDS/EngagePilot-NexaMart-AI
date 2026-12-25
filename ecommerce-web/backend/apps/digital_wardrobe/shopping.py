
from decimal import Decimal, InvalidOperation

from apps.outfit_recommender.engine import (
    catalog_queryset,
    product_snapshot,
    gender_compatible,
)

from apps.outfit_recommender.colors import (
    color_compatibility,
)

from .models import WardrobeItem
from .recommendations import missing_categories


SUPPORTED_ROLES = {
    "top",
    "bottom",
    "full_outfit",
    "footwear",
    "outerwear",
    "accessory",
    "bag",
    "scarf",
}


def normalize(value):
    return str(value or "").strip().casefold()


def money(value):
    try:
        number = Decimal(str(value))

        if not number.is_finite() or number < 0:
            raise ValueError("Invalid monetary amount.")

        return number

    except (InvalidOperation, TypeError):
        raise ValueError("Invalid monetary amount.")


def wardrobe_snapshot(item):
    return {
        "id": item.pk,
        "name": item.name,
        "category": item.category,
        "color_name": item.color_name,
        "color_hex": item.color_hex,
        "season": item.season,
        "fabric": item.fabric,
        "clothing_type": item.clothing_type,
        "is_favorite": item.is_favorite,
        "size": item.size,
    }


def filter_options(
    options,
    budget=None,
    size=None,
):
    output = []

    max_price = (
        money(budget)
        if budget is not None
        else None
    )

    for option in options:

        if int(option.get("stock") or 0) <= 0:
            continue

        try:
            price = money(option.get("price"))
        except ValueError:
            continue

        if max_price is not None and price > max_price:
            continue

        if size:
            if normalize(option.get("size")) != normalize(size):
                continue

        output.append({
            **option,
            "price": str(price),
        })

    return output


def color_score(owned, option):

    scores = []
    reasons = []

    for item in owned:

        match = color_compatibility(
            item.get("color_name") or "",
            option.get("color") or "",
            first_hex=item.get("color_hex") or "",
            second_hex=option.get("color_code") or "",
        )

        if (
            match.get("assessed")
            and match.get("score") is not None
        ):
            scores.append(float(match["score"]))

            if match.get("reason"):
                reasons.append(match["reason"])

    if not scores:
        return None, []

    return (
        round(sum(scores) / len(scores), 2),
        list(dict.fromkeys(reasons))[:3],
    )


def weather_score(season, temperature):

    if temperature is None:
        return None

    temperature = float(temperature)

    if not -50 <= temperature <= 60:
        raise ValueError("Invalid temperature.")

    season = str(season or "").upper()

    if season == "ALL_SEASON":
        return 85

    if season == "SUMMER":
        if temperature >= 28:
            return 100
        if temperature >= 20:
            return 75
        return 25

    if season == "WINTER":
        if temperature <= 15:
            return 100
        if temperature <= 23:
            return 75
        return 20

    return None


def score_option(
    owned,
    candidate,
    option,
    preferences=None,
    temperature=None,
):
    preferences = preferences or {}

    factors = [(100, 25)]

    reasons = [
        "Completes a missing wardrobe category."
    ]

    considerations = []

    color, color_reasons = color_score(
        owned,
        option,
    )

    if color is not None:
        factors.append((color, 35))
        reasons.extend(color_reasons)
    else:
        considerations.append(
            "Color compatibility could not be assessed."
        )

    styles = {
        str(item.get("clothing_type")).upper()
        for item in owned
        if item.get("clothing_type") in (
            "EASTERN", "WESTERN"
        )
    }

    candidate_style = candidate.get("clothing_type")

    if styles and candidate_style in (
        "EASTERN", "WESTERN"
    ):
        if candidate_style in styles:
            factors.append((100, 15))
            reasons.append("Matches your clothing style.")
        else:
            factors.append((40, 15))
            considerations.append(
                "Different clothing style."
            )

    weather = weather_score(
        candidate.get("season"),
        temperature,
    )

    if weather is not None:
        factors.append((weather, 15))

        if weather >= 75:
            reasons.append(
                "Suitable for the selected temperature."
            )
        else:
            considerations.append(
                "Season may not suit the selected temperature."
            )

    favorite_colors = {
        normalize(value)
        for value in preferences.get("favorite_colors", [])
        if isinstance(value, str) and value.strip()
    }

    favorite_fabrics = {
        normalize(value)
        for value in preferences.get("favorite_fabrics", [])
        if isinstance(value, str) and value.strip()
    }

    if favorite_colors and option.get("color"):
        if normalize(option["color"]) in favorite_colors:
            factors.append((100, 10))
            reasons.append("Matches a favorite color.")
        else:
            factors.append((60, 10))

    if favorite_fabrics and candidate.get("fabric"):
        if normalize(candidate["fabric"]) in favorite_fabrics:
            factors.append((100, 10))
            reasons.append("Matches a preferred fabric.")
        else:
            factors.append((60, 10))

    score = sum(
        value * weight for value, weight in factors
    ) / sum(
        weight for _, weight in factors
    )

    if color is None:
        score = min(score, 70)

    return {
        "score": round(max(0, min(score, 100)), 2),
        "color_score": color,
        "weather_score": weather,
        "reasons": list(dict.fromkeys(reasons)),
        "considerations": considerations,
    }


def load_preferences(user, enabled):

    if not enabled:
        return {}

    from apps.fashion_profile.models import FashionProfile

    profile = FashionProfile.objects.filter(
        user=user,
        personalization_enabled=True,
    ).first()

    if not profile:
        return {}

    return {
        "favorite_colors": profile.favorite_colors or [],
        "favorite_fabrics": profile.favorite_fabrics or [],
        "preferred_size": profile.preferred_size,
        "maximum_budget": profile.maximum_budget,
        "preferred_collection": profile.preferred_collection,
    }


def recommend_shopping(
    *,
    user,
    item_id=None,
    category=None,
    budget=None,
    size=None,
    gender=None,
    temperature=None,
    use_profile=False,
    limit=5,
):
    if (
        not getattr(user, "is_authenticated", False)
        or str(getattr(user, "role", "")).upper()
        != "CUSTOMER"
    ):
        raise PermissionError(
            "Authenticated customer required."
        )

    limit = max(1, min(int(limit), 10))

    if category and category not in SUPPORTED_ROLES:
        raise ValueError("Unsupported clothing category.")

    if gender:
        gender = str(gender).strip().upper()

        if gender not in ("MEN", "WOMEN", "KIDS", "UNISEX"):
            raise ValueError("Invalid collection.")

    if temperature is not None:
        temperature = float(temperature)

        if not -50 <= temperature <= 60:
            raise ValueError("Invalid temperature.")

    preferences = load_preferences(
        user,
        use_profile,
    )

    if budget is None:
        budget = preferences.get("maximum_budget")

    if budget is not None:
        budget = money(budget)

    if not gender:
        preferred = str(
            preferences.get("preferred_collection") or ""
        ).upper()

        if preferred in ("MEN", "WOMEN", "KIDS"):
            gender = preferred

    wardrobe = list(
        WardrobeItem.objects.filter(
            owner=user,
            is_archived=False,
        ).exclude(
            category="other"
        ).order_by("id")
    )

    owned = [
        wardrobe_snapshot(item)
        for item in wardrobe
    ]

    clean = [
        wardrobe_snapshot(item)
        for item in wardrobe
        if item.laundry_status == "CLEAN"
    ]

    base = None

    if item_id is not None:
        base = next(
            (
                item for item in clean
                if item["id"] == item_id
            ),
            None,
        )

        if not base:
            raise ValueError(
                "Selected wardrobe item is unavailable."
            )

    groups = {}

    for item in clean:
        groups.setdefault(
            item["category"], []
        ).append(item)

    gaps = missing_categories(groups, base)

    missing = (
        gaps[0]["missing"]
        if gaps else []
    )

    targets = (
        [category]
        if category else missing
    )

    owned_roles = {
        item["category"]
        for item in owned
    }

    temporarily_unavailable = [
        role for role in targets
        if role in owned_roles and not groups.get(role)
    ]

    if not category:
        targets = [
            role for role in targets
            if role not in temporarily_unavailable
        ]

    if not targets:
        return {
            "success": True,
            "missing_items": missing,
            "temporarily_unavailable": temporarily_unavailable,
            "recommendations": {},
            "total_recommendations": 0,
            "profile_used": bool(preferences),
            "message": (
                "Check your laundry before buying more items."
                if temporarily_unavailable
                else "No essential wardrobe gaps detected."
            ),
        }

    existing_names = {
        normalize(item["name"])
        for item in owned
    }

    output = {
        role: [] for role in targets
    }

    for product in catalog_queryset():

        candidate = product_snapshot(product)

        if not candidate:
            continue

        role = candidate["role"]

        if role not in targets:
            continue

        if normalize(candidate["name"]) in existing_names:
            continue

        candidate_gender = str(
            candidate.get("gender") or ""
        ).strip().upper()

        if gender == "KIDS":
            if candidate_gender != "KIDS":
                continue

        elif gender == "UNISEX":
            if candidate_gender != "UNISEX":
                continue

        elif gender in ("MEN", "WOMEN"):
            if candidate_gender not in (gender, "UNISEX"):
                continue

        elif candidate_gender not in (
            "MEN", "WOMEN", "UNISEX"
        ):
            continue

        selected_size = size

        if not selected_size and role in (
            "top",
            "bottom",
            "outerwear",
            "full_outfit",
        ):
            selected_size = preferences.get("preferred_size")

        options = filter_options(
            candidate["options"],
            budget=budget,
            size=selected_size,
        )

        if not options:
            continue

        if base:
            reference = [base]
        else:
            reference = [
                item for item in clean
                if item["category"] != role
            ]

            reference.sort(
                key=lambda item: (
                    -int(item["is_favorite"]),
                    item["id"],
                )
            )

            reference = reference[:12]

        ranked = []

        for option in options:

            scoring = score_option(
                reference,
                candidate,
                option,
                preferences,
                temperature,
            )

            ranked.append({
                **option,
                **scoring,
            })

        ranked.sort(
            key=lambda entry: (
                -entry["score"],
                money(entry["price"]),
                entry["variant_id"] or 0,
            )
        )

        best = ranked[0]

        matching = [
            option for option in ranked
            if (
                option.get("color") == best.get("color")
                and option.get("color_code")
                == best.get("color_code")
            )
        ]

        output[role].append({
            "id": candidate["id"],
            "name": candidate["name"],
            "slug": candidate["slug"],
            "role": role,
            "image": candidate["image"],
            "fabric": candidate["fabric"],
            "season": candidate["season"],
            "gender": candidate["gender"],
            "price": best["price"],
            "currency": "PKR",
            "match_score": best["score"],
            "color_score": best["color_score"],
            "weather_score": best["weather_score"],
            "recommended_color": best.get("color"),
            "recommended_color_hex": best.get("color_code"),
            "recommended_variant_id": best.get("variant_id"),
            "available_sizes": sorted({
                str(option["size"])
                for option in matching
                if option.get("size")
            }),
            "available_stock": sum(
                option["stock"]
                for option in matching
            ),
            "requires_variant_selection": (
                best["variant_id"] is not None
            ),
            "reasons": best["reasons"],
            "considerations": best["considerations"],
            "product_url": (
                "/products/" + candidate["slug"]
            ),
        })

    for role, entries in output.items():

        entries.sort(
            key=lambda entry: (
                -entry["match_score"],
                money(entry["price"]),
                entry["id"],
            )
        )

        output[role] = entries[:limit]

    total = sum(
        len(entries)
        for entries in output.values()
    )

    return {
        "success": True,
        "source": "live_nexamart_catalog",
        "missing_items": missing,
        "temporarily_unavailable": temporarily_unavailable,
        "available_wardrobe_items": len(clean),
        "total_recommendations": total,
        "recommendations": output,
        "budget": str(budget) if budget is not None else None,
        "budget_type": "maximum_per_product",
        "temperature": temperature,
        "profile_used": bool(preferences),
        "message": (
            "Matching products found."
            if total else
            "No matching products are currently available."
        ),
        "notice": (
            "Style scores are estimates. "
            "Confirm size, price and availability before purchase."
        ),
    }
