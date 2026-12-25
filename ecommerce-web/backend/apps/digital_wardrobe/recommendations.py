from .context_intelligence import (
    build_context,
    score_context,
)


from itertools import (
    combinations,
    product,
)

from heapq import nlargest

from django.db.models import Max, Count
from django.utils import timezone

from apps.outfit_recommender.colors import (
    color_compatibility,
)

from .models import WardrobeItem


CORE_TEMPLATES = [
    ("top", "bottom", "footwear"),
    ("full_outfit", "footwear"),
]

OPTIONAL_ROLES = [
    "outerwear",
    "accessory",
    "bag",
    "scarf",
]

ROLE_LIMIT = 20


def item_data(item):

    last_worn = getattr(
        item,
        "last_worn",
        None,
    )

    days_since_worn = None

    if last_worn:

        days_since_worn = max(
            0,
            (timezone.localdate() - last_worn).days,
        )

    return {
        "id": item.pk,
        "name": item.name,
        "category": item.category,
        "clothing_type": item.clothing_type,
        "color_name": item.color_name,
        "color_hex": item.color_hex,
        "fabric": item.fabric,
        "size": item.size,
        "brand": item.brand,
        "season": item.season,
        "occasions": item.occasions,
        "is_favorite": item.is_favorite,
        "wear_count": getattr(
            item,
            "wear_count",
            0,
        ),
        "last_worn": (
            last_worn.isoformat()
            if last_worn
            else None
        ),
        "days_since_worn": days_since_worn,
        "has_image": bool(item.image),
        "image_endpoint": (
            f"/digital-wardrobe/items/{item.pk}/image/"
            if item.image
            else None
        ),
    }


def freshness_score(item):

    days = item.get("days_since_worn")

    if days is None:
        return 100

    if days == 0:
        return 10

    if days <= 2:
        return 30

    if days <= 5:
        return 55

    if days <= 10:
        return 80

    return 100


def pair_score(first, second):

    color = color_compatibility(
        first.get("color_name"),
        second.get("color_name"),
        first_hex=first.get("color_hex"),
        second_hex=second.get("color_hex"),
    )

    first_style = first.get("clothing_type")
    second_style = second.get("clothing_type")

    first_season = first.get("season")
    second_season = second.get("season")

    factors = []

    reasons = []

    if color["assessed"]:

        factors.append(
            (color["score"], 60)
        )

        reasons.append(color["reason"])

    if (
        first_style in ("EASTERN", "WESTERN")
        and second_style in ("EASTERN", "WESTERN")
    ):

        if first_style == second_style:

            factors.append((100, 25))

            reasons.append(
                "Matching clothing styles."
            )

        else:

            factors.append((40, 25))

    if first_season and second_season:

        if (
            first_season == second_season
            or "ALL_SEASON" in (
                first_season,
                second_season,
            )
        ):

            factors.append((95, 15))

        else:

            factors.append((35, 15))

    if not factors:

        return {
            "score": 50,
            "reasons": [],
            "color_assessed": False,
        }

    calculated = sum(
        score * weight
        for score, weight in factors
    ) / sum(
        weight for score, weight in factors
    )

    if not color["assessed"]:

        calculated = min(
            calculated,
            70,
        )

    return {
        "score": round(calculated, 2),
        "reasons": reasons,
        "color_assessed": color["assessed"],
    }


def score_outfit(
    items,
    prefer_favorites=True,
    avoid_recent=True,
    pair_cache=None,
):

    if pair_cache is None:
        pair_cache = {}

    pairs = []

    for left, right in combinations(items, 2):

        key = tuple(sorted([
            left["id"],
            right["id"],
        ]))

        if key not in pair_cache:

            pair_cache[key] = pair_score(
                left,
                right,
            )

        pairs.append(pair_cache[key])

    compatibility = (
        sum(pair["score"] for pair in pairs)
        / len(pairs)
        if pairs else 50
    )

    freshness = sum(
        freshness_score(item)
        for item in items
    ) / len(items)

    favorite_count = sum(
        bool(item.get("is_favorite"))
        for item in items
    )

    factors = [
        (compatibility, 75),
    ]

    if avoid_recent:
        factors.append((freshness, 20))

    if prefer_favorites:

        favorite_score = (
            favorite_count / len(items)
        ) * 100

        factors.append(
            (favorite_score, 5)
        )

    score = sum(
        value * weight
        for value, weight in factors
    ) / sum(
        weight for value, weight in factors
    )

    reasons = []

    for pair in pairs:
        reasons.extend(pair["reasons"])

    if favorite_count and prefer_favorites:

        reasons.append(
            "Includes your favorite clothing."
        )

    if avoid_recent and freshness >= 85:

        reasons.append(
            "Prioritizes pieces not worn recently."
        )

    unknown = sum(
        not pair["color_assessed"]
        for pair in pairs
    )

    return {
        "score": round(score, 2),
        "compatibility_score": round(
            compatibility, 2
        ),
        "freshness_score": round(
            freshness, 2
        ),
        "favorite_count": favorite_count,
        "color_pairs_unassessed": unknown,
        "reasons": list(
            dict.fromkeys(reasons)
        )[:6],
    }


def eligible_templates(base):

    if not base:
        return CORE_TEMPLATES

    role = base["category"]

    if role in OPTIONAL_ROLES:
        return CORE_TEMPLATES

    return [
        template
        for template in CORE_TEMPLATES
        if role in template
    ]


def missing_categories(groups, base=None):

    templates = eligible_templates(base)

    missing = []

    for template in templates:

        required = [
            role
            for role in template
            if not groups.get(role)
        ]

        missing.append({
            "template": list(template),
            "missing": required,
        })

    return sorted(
        missing,
        key=lambda entry: len(entry["missing"]),
    )


def generate_wardrobe_outfits(
    *,
    user,
    item_id=None,
    limit=3,
    prefer_favorites=True,
    avoid_recent=True,
    include_accessories=True,
    city=None,
    temperature=None,
    occasion=None,
):

    if (
        not getattr(user, "is_authenticated", False)
        or str(getattr(user, "role", "")).upper()
        != "CUSTOMER"
    ):

        raise PermissionError(
            "Authenticated customer required."
        )

    limit = max(1, min(int(limit), 5))

    context = build_context(
        city=city,
        temperature=temperature,
        occasion=occasion,
    )

    queryset = (
        WardrobeItem.objects
        .filter(
            owner=user,
            is_archived=False,
            laundry_status="CLEAN",
        )
        .exclude(category="other")
        .annotate(
            last_worn=Max(
                "wear_history__worn_on"
            ),
            wear_count=Count(
                "wear_history",
                distinct=True,
            ),
        )
        .order_by("id")
    )

    items = [
        item_data(item)
        for item in queryset
    ]

    base = None

    if item_id is not None:

        base = next(
            (
                item for item in items
                if item["id"] == item_id
            ),
            None,
        )

        if base is None:

            raise ValueError(
                "Selected item is unavailable."
            )

    groups = {}

    for item in items:

        groups.setdefault(
            item["category"],
            [],
        ).append(item)

    for role, entries in groups.items():

        entries.sort(
            key=lambda item: (
                -int(
                    prefer_favorites
                    and item["is_favorite"]
                ),
                -(
                    freshness_score(item)
                    if avoid_recent else 0
                ),
                item["id"],
            )
        )

    truncated = any(
        len(entries) > ROLE_LIMIT
        for entries in groups.values()
    )

    for role, entries in groups.items():

        groups[role] = entries[:ROLE_LIMIT]

    if base:

        groups[base["category"]] = [base]

    gaps = missing_categories(
        groups,
        base,
    )

    templates = eligible_templates(base)

    pair_cache = {}

    def candidates():

        for template in templates:

            if any(
                not groups.get(role)
                for role in template
            ):
                continue

            pools = [
                groups[role]
                for role in template
            ]

            for combination in product(*pools):

                core = list(combination)

                if (
                    base
                    and base["category"] in OPTIONAL_ROLES
                ):
                    core.append(base)

                data = score_outfit(
                    core,
                    prefer_favorites,
                    avoid_recent,
                    pair_cache,
                )

                data = score_context(
                    core,
                    data,
                    context,
                )

                yield {
                    **data,
                    "items": core,
                    "core_roles": list(template),
                    "complete": True,
                }

    selected = nlargest(
        limit,
        candidates(),
        key=lambda look: look["score"],
    )

    for look in selected:

        extras = []

        if include_accessories:

            for role in OPTIONAL_ROLES:

                if any(
                    item["category"] == role
                    for item in look["items"]
                ):
                    continue

                options = groups.get(role, [])

                if not options:
                    continue

                def extra_context_score(candidate):

                    combined = look["items"] + [candidate]

                    base_score = score_outfit(
                        combined,
                        prefer_favorites,
                        avoid_recent,
                        pair_cache,
                    )

                    return score_context(
                        combined,
                        base_score,
                        context,
                    )["score"]

                best = max(
                    options,
                    key=extra_context_score,
                )

                extra_score = extra_context_score(best)

                if extra_score >= look["score"] - 8:

                    extras.append({
                        "item": best,
                        "combined_score": extra_score,
                    })

        look["optional_items"] = extras

    return {
        "success": True,
        "source": "personal_wardrobe",
        "weather": context["weather"],
        "weather_category": context["weather_category"],
        "weather_guidance": context["weather_guidance"],
        "occasion": context["occasion"],
        "selected_item": base,
        "available_items": len(items),
        "total_looks": len(selected),
        "best_look": (
            selected[0] if selected else None
        ),
        "alternatives": selected[1:],
        "looks": selected,
        "missing_items": (
            gaps[0]["missing"]
            if gaps and not selected
            else []
        ),
        "missing_by_template": (
            gaps if not selected else []
        ),
        "candidate_limit_per_category": ROLE_LIMIT,
        "candidate_limit_applied": truncated,
        "message": (
            "Your personal outfits are ready."
            if selected else
            "Add more available clothing to complete a look."
        ),
        "notice": (
            "Styling scores are rule-based estimates. "
            "Archived and non-clean items are excluded."
        ),
    }
