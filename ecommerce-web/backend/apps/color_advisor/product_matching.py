import re
from functools import lru_cache

from django.db.models import Q

from apps.products.models import Product

from .color_library import (
    BASE_COLORS,
    hex_to_rgb,
    rgb_to_lab,
    color_distance,
)


COLOR_ALIASES = {
    "olive green": "Olive",
    "dark green": "Green",
    "forest green": "Green",
    "bottle green": "Emerald",
    "navy": "Navy Blue",
    "royal blue": "Blue",
    "light blue": "Sky Blue",
    "burgundy": "Maroon",
    "wine": "Maroon",
    "off white": "Cream",
    "ivory": "Cream",
    "cream white": "Cream",
    "charcoal": "Grey",
    "gray": "Grey",
    "silver": "Grey",
    "coffee": "Brown",
    "camel": "Beige",
    "khaki": "Beige",
    "tan": "Beige",
    "violet": "Purple",
    "lilac": "Lavender",
    "aqua": "Turquoise",
    "magenta": "Pink",
    "golden": "Gold",
    "jet black": "Black",
}


@lru_cache(maxsize=512)
def resolve_color(name):

    name = str(name).strip().casefold()
    name = re.sub(r"[-_]+", " ", name)
    name = " ".join(name.split())

    if re.fullmatch(r"#[0-9a-f]{6}", name):
        return name.upper()

    exact_colors = {
        key.casefold(): value
        for key, value in BASE_COLORS.items()
    }

    if name in exact_colors:
        return exact_colors[name]

    if name in COLOR_ALIASES:
        return BASE_COLORS[COLOR_ALIASES[name]]

    return None


def extract_product_colors(product):

    colors = []

    variants = product.variants.all()

    if variants.exists():

        for variant in variants:

            if not variant.is_active or variant.stock <= 0:
                continue

            for option in variant.options.all():

                attribute = option.attribute.name.casefold()

                if attribute not in ("color", "colour"):
                    continue

                name = str(option.value.value).strip()

                hex_value = resolve_color(name)

                if hex_value:
                    colors.append({
                        "name": name,
                        "hex": hex_value,
                        "variant_id": variant.pk,
                        "stock": variant.stock,
                    })

    elif product.stock > 0:

        names = sorted(
            list(BASE_COLORS) + list(COLOR_ALIASES),
            key=len,
            reverse=True
        )

        for name in names:

            pattern = (
                r"\b" + re.escape(name.casefold()) + r"\b"
            )

            if re.search(pattern, product.name.casefold()):

                hex_value = resolve_color(name)

                if hex_value:
                    colors.append({
                        "name": name,
                        "hex": hex_value,
                        "variant_id": None,
                        "stock": product.stock,
                    })
                    break

    return colors


def match_products(palettes, gender="", limit=24):

    recommended = {}

    for category, colors in palettes.items():

        for color in colors:

            key = color["hex"]

            if key not in recommended:
                recommended[key] = {
                    **color,
                    "categories": [],
                }

            recommended[key]["categories"].append(category)

    if not recommended:
        return []

    products = Product.objects.filter(
        is_active=True,
        category__is_active=True,
        gender__in=["MEN", "WOMEN", "UNISEX"],
    ).prefetch_related(
        "images",
        "variants__options__attribute",
        "variants__options__value",
    )

    if gender:
        products = products.filter(
            Q(gender=gender) | Q(gender="UNISEX")
        )

    results = []

    for product in products.iterator(chunk_size=100):

        product_colors = extract_product_colors(product)

        best_match = None

        for product_color in product_colors:

            lab = rgb_to_lab(
                hex_to_rgb(product_color["hex"])
            )

            for target in recommended.values():

                distance = color_distance(
                    lab, target["lab"]
                )

                if distance > 25:
                    continue

                style_score = target.get("style_score", 50)

                score = round(
                    70 * max(0, 1 - distance / 25)
                    + 0.30 * style_score,
                    2
                )

                if (
                    best_match is None
                    or score > best_match["ranking_score"]
                ):

                    best_match = {
                        "product_color": product_color["name"],
                        "product_hex": product_color["hex"],
                        "recommended_color": target["name"],
                        "recommended_hex": target["hex"],
                        "color_distance": distance,
                        "ranking_score": score,
                        "palette_categories": target["categories"],
                        "variant_id": product_color["variant_id"],
                        "variant_stock": product_color["stock"],
                    }

        if best_match is None:
            continue

        image = product.images.first()

        results.append({
            "id": product.pk,
            "name": product.name,
            "slug": product.slug,
            "price": str(product.final_price),
            "image": image.image.url if image else None,
            "gender": product.gender,
            "matched_colors": [best_match["product_color"]],
            **best_match,
        })

    results.sort(
        key=lambda item: item["ranking_score"],
        reverse=True
    )

    return results[:limit]
