
import re

from .colors import color_compatibility


FASHION_CATEGORIES = {
    "fashion-clothing",
    "fashion-accessories",
    "shoes-footwear",
    "men-eastern-wear",
    "men-western-wear",
    "women-eastern-wear",
    "women-western-wear",
    "kids-wear",
    "summer-collection",
    "winter-collection",
}


ROLE_PATTERNS = [
    ("full_outfit", r"shalwar kameez|suit|dress|gown|lehenga|saree"),
    ("bottom", r"jeans|trousers?|pants?|shalwar|pajama|skirt|chinos"),
    ("footwear", r"shoes?|sneakers?|slides?|sandals?|heels?|chappal|loafers?|boots?|khussa"),
    ("bag", r"handbag|purse|clutch|backpack|bag"),
    ("accessory", r"watch|belt|bracelet|necklace|earrings?|sunglasses|ring|jewellery"),
    ("scarf", r"dupatta|scarf|shawl"),
    ("outerwear", r"jacket|coat|blazer|cardigan|waistcoat"),
    ("top", r"kurta|kurti|t-shirt|tshirt|shirt|hoodie|sweater|blouse|top"),
]


MATCHING_ROLES = {
    "top": ["bottom", "footwear", "outerwear", "accessory", "bag", "scarf"],
    "bottom": ["top", "footwear", "outerwear", "accessory", "bag"],
    "full_outfit": ["footwear", "accessory", "bag", "scarf"],
    "footwear": ["top", "bottom", "full_outfit", "accessory", "bag"],
    "bag": ["top", "bottom", "full_outfit", "footwear", "accessory"],
    "accessory": ["top", "bottom", "full_outfit", "footwear", "bag"],
    "outerwear": ["top", "bottom", "footwear", "accessory"],
    "scarf": ["top", "full_outfit", "footwear", "bag"],
}


def detect_role(name, category_slug):

    category_slug = str(category_slug or "").strip().lower()

    if category_slug not in FASHION_CATEGORIES:
        return None

    name = str(name or "").strip().casefold()

    if category_slug == "shoes-footwear":
        return "footwear"

    for role, pattern in ROLE_PATTERNS:
        if re.search(
            r"\b(?:" + pattern + r")\b",
            name,
        ):
            return role

    return None


def normalize_gender(value):
    return str(value or "").strip().upper()


def gender_compatible(first, second):

    first = normalize_gender(first)
    second = normalize_gender(second)

    if "KIDS" in (first, second):
        return first == second

    if not first or not second:
        return True

    if "UNISEX" in (first, second):
        return True

    return first == second


def style_compatible(first, second):

    first = str(first or "").upper()
    second = str(second or "").upper()

    if not first or not second:
        return None

    return first == second


def available_options(product):

    variants = list(product.variants.all())

    if not variants:

        if product.stock <= 0:
            return []

        return [{
            "variant_id": None,
            "sku": product.sku,
            "size": None,
            "color": None,
            "color_code": None,
            "stock": product.stock,
            "price": str(product.final_price),
        }]

    options = []

    for variant in variants:

        if not variant.is_active or variant.stock <= 0:
            continue

        color = None
        color_code = None
        size = None

        for option in variant.options.all():

            attribute = str(
                option.attribute.name
            ).strip().casefold()

            value = option.value

            if attribute in ("color", "colour"):

                color = str(value.value).strip()

                color_code = getattr(
                    value,
                    "color_code",
                    None,
                )

            elif attribute == "size":
                size = str(value.value).strip()

        price = getattr(
            variant,
            "final_price",
            None,
        )

        if price is None:

            price = getattr(
                variant,
                "price_override",
                None,
            )

        if price is None:
            price = product.final_price

        options.append({
            "variant_id": variant.pk,
            "sku": variant.sku,
            "size": size,
            "color": color,
            "color_code": color_code,
            "stock": variant.stock,
            "price": str(price),
        })

    return options


def product_snapshot(product):

    role = detect_role(
        product.name,
        product.category.slug,
    )

    if not role:
        return None

    if not product.is_active or not product.category.is_active:
        return None

    options = available_options(product)

    if not options:
        return None

    images = list(product.images.all())

    primary = next(
        (image for image in images if image.is_primary),
        images[0] if images else None,
    )

    return {
        "id": product.pk,
        "name": product.name,
        "slug": product.slug,
        "category": product.category.name,
        "role": role,
        "gender": product.gender,
        "clothing_type": product.clothing_type,
        "fabric": product.fabric,
        "fit": product.fit,
        "season": product.season,
        "price": str(product.final_price),
        "image": (
            primary.image.url
            if primary and primary.image
            else None
        ),
        "stock": sum(
            option["stock"]
            for option in options
        ),
        "options": options,
    }


def evaluate_candidate(base, candidate, base_option):

    if base["id"] == candidate["id"]:
        return None

    roles = MATCHING_ROLES.get(
        base["role"],
        [],
    )

    if candidate["role"] not in roles:
        return None

    if not gender_compatible(
        base["gender"],
        candidate["gender"],
    ):
        return None

    if candidate["stock"] <= 0:
        return None

    style = style_compatible(
        base["clothing_type"],
        candidate["clothing_type"],
    )

    reasons = []
    considerations = []

    score = 45

    reasons.append(
        "Complementary clothing category."
    )

    if style is True:
        score += 15
        reasons.append("Matching clothing style.")

    elif style is False:
        considerations.append(
            "Different clothing styles."
        )

    else:
        considerations.append(
            "Clothing style is not specified."
        )

    if not candidate["gender"]:
        considerations.append(
            "Collection and sizing are not verified."
        )

    best_option = None
    best_match = None
    best_color_score = -1

    for option in candidate["options"]:

        match = color_compatibility(
            base_option.get("color"),
            option.get("color"),
            first_hex=base_option.get("color_code"),
            second_hex=option.get("color_code"),
        )

        color_score = match["score"]

        comparable = (
            color_score
            if color_score is not None
            else -1
        )

        if best_option is None or comparable > best_color_score:

            best_option = option
            best_match = match
            best_color_score = comparable

    if best_option is None:
        return None

    if best_match["assessed"]:

        score += best_match["score"] * 0.30

        reasons.append(
            best_match["reason"]
        )

    else:
        considerations.append(
            "Product color is not available."
        )

    if (
        base.get("season")
        and candidate.get("season")
        and (
            base["season"] == candidate["season"]
            or "ALL_SEASON" in (
                base["season"],
                candidate["season"],
            )
        )
    ):
        score += 10
        reasons.append("Compatible clothing season.")

    matched_options = [
        option
        for option in candidate["options"]
        if (
            option["color"] == best_option["color"]
            and option["color_code"] == best_option["color_code"]
        )
    ]

    return {
        **candidate,
        "match_score": round(min(score, 100), 2),
        "color_match": best_match,
        "recommended_color": best_option["color"],
        "matching_options": matched_options,
        "requires_variant_selection": any(
            item["variant_id"] is not None
            for item in matched_options
        ),
        "reasons": reasons,
        "considerations": considerations,
    }


def catalog_queryset():

    from apps.products.models import Product

    return (
        Product.objects
        .filter(
            is_active=True,
            category__is_active=True,
            category__slug__in=FASHION_CATEGORIES,
        )
        .select_related("category")
        .prefetch_related(
            "images",
            "variants__options__attribute",
            "variants__options__value",
        )
        .order_by("id")
    )


def recommend_outfit(
    product_id,
    variant_id=None,
    alternatives_per_role=3,
):

    from apps.products.models import Product

    queryset = catalog_queryset()

    try:
        product = queryset.get(pk=product_id)

    except Product.DoesNotExist:
        raise ValueError(
            "Fashion product not found."
        )

    base = product_snapshot(product)

    if base is None:
        raise ValueError(
            "Product unavailable or unsupported."
        )

    if variant_id is not None:

        base_option = next(
            (
                option
                for option in base["options"]
                if option["variant_id"] == variant_id
            ),
            None,
        )

        if base_option is None:
            raise ValueError(
                "Selected variant is unavailable."
            )

    else:

        colors = {
            (
                option["color"],
                option["color_code"],
            )
            for option in base["options"]
        }

        if len(colors) > 1:
            raise ValueError(
                "Select a color variant first."
            )

        base_option = base["options"][0]

    groups = {}

    for candidate_product in queryset.exclude(pk=product_id):

        candidate = product_snapshot(
            candidate_product
        )

        if candidate is None:
            continue

        recommendation = evaluate_candidate(
            base,
            candidate,
            base_option,
        )

        if recommendation is None:
            continue

        role = recommendation["role"]

        groups.setdefault(role, []).append(
            recommendation
        )

    limit = max(
        1,
        min(int(alternatives_per_role), 5),
    )

    for role in groups:

        groups[role] = sorted(
            groups[role],
            key=lambda item: (
                -item["match_score"],
                item["id"],
            ),
        )[:limit]

    required_roles = {
        "top": ["bottom", "footwear"],
        "bottom": ["top", "footwear"],
        "full_outfit": ["footwear"],
        "outerwear": ["top", "bottom", "footwear"],
    }.get(base["role"], [])

    missing = [
        role
        for role in required_roles
        if not groups.get(role)
    ]

    return {
        "base_product": base,
        "base_color": base_option["color"],
        "selected_variant_id": variant_id,
        "recommendation_groups": groups,
        "total_recommendations": sum(
            len(items)
            for items in groups.values()
        ),
        "missing_roles": missing,
        "required_roles_available": (
            not missing if required_roles else None
        ),
        "method": "Rule-based outfit compatibility",
        "notice": (
            "Recommendations depend on available catalog data. "
            "Confirm your size and variant before adding to cart."
        ),
    }
