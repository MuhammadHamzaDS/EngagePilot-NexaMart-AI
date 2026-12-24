from django.db.models import (
    Avg,
    Count,
    Q,
    Prefetch,
)

from apps.products.models import Product

from apps.variants.models import (
    ProductVariant,
    ProductVariantOption,
)

from apps.fabric_intelligence.engine import get_fabric

from .engine import compare_products


SIZE_ORDER = {
    "XXS": 0,
    "XS": 1,
    "S": 2,
    "M": 3,
    "L": 4,
    "XL": 5,
    "XXL": 6,
    "XXXL": 7,
    "4XL": 8,
    "5XL": 9,
}


def validate_product_ids(product_ids):

    if not isinstance(product_ids, list):
        raise ValueError("Product IDs must be a list.")

    if not 2 <= len(product_ids) <= 4:
        raise ValueError("Select between 2 and 4 products.")

    if any(
        type(item) is not int or item <= 0
        for item in product_ids
    ):
        raise ValueError("Invalid product identifier.")

    if len(set(product_ids)) != len(product_ids):
        raise ValueError("Duplicate products are not allowed.")

    return product_ids


def comparison_queryset():

    approved = Q(reviews__is_approved=True)

    options = ProductVariantOption.objects.select_related(
        "attribute",
        "value",
    )

    variants = ProductVariant.objects.prefetch_related(
        Prefetch(
            "options",
            queryset=options,
        )
    )

    return (
        Product.objects
        .filter(
            is_active=True,
            category__is_active=True,
        )
        .select_related("category")
        .annotate(
            average_rating=Avg(
                "reviews__rating",
                filter=approved,
            ),
            review_count=Count(
                "reviews",
                filter=approved,
                distinct=True,
            ),
        )
        .prefetch_related(
            "images",
            Prefetch(
                "variants",
                queryset=variants,
            ),
        )
    )


def extract_inventory(product):

    variants = list(product.variants.all())

    sizes = set()
    colors = {}
    available_variants = []
    prices = []
    stock = 0

    if not variants:

        return {
            "has_variants": False,
            "available_stock": product.stock,
            "in_stock": product.stock > 0,
            "available_sizes": [],
            "available_colors": [],
            "color_details": [],
            "variants": [],
            "minimum_price": str(product.final_price),
            "maximum_price": str(product.final_price),
        }

    for variant in variants:

        if not variant.is_active or variant.stock <= 0:
            continue

        size = ""
        color = ""
        color_code = ""
        valid = True

        for option in variant.options.all():

            if (
                not option.attribute.is_active
                or not option.value.is_active
                or option.value.attribute_id != option.attribute_id
            ):
                valid = False
                break

            attribute = option.attribute.slug

            if attribute == "size":
                size = option.value.value.strip().upper()

            elif attribute == "color":
                color = (
                    option.value.display_value
                    or option.value.value
                ).strip()

                color_code = option.value.color_code

        if not valid:
            continue

        if size:
            sizes.add(size)

        if color:

            if color not in colors:
                colors[color] = {
                    "name": color,
                    "hex": color_code,
                    "stock": 0,
                }

            colors[color]["stock"] += variant.stock

        price = (
            variant.price_override
            if variant.price_override is not None
            else product.final_price
        )

        prices.append(price)
        stock += variant.stock

        available_variants.append({
            "id": variant.pk,
            "sku": variant.sku,
            "size": size,
            "color": color,
            "color_code": color_code,
            "stock": variant.stock,
            "price": str(price),
        })

    return {
        "has_variants": True,

        "available_stock": stock,

        "in_stock": stock > 0,

        "available_sizes": sorted(
            sizes,
            key=lambda value: (
                SIZE_ORDER.get(value, 100),
                value,
            ),
        ),

        "available_colors": sorted(colors.keys()),

        "color_details": [
            colors[name] for name in sorted(colors)
        ],

        "variants": available_variants,

        "minimum_price": (
            str(min(prices)) if prices else None
        ),

        "maximum_price": (
            str(max(prices)) if prices else None
        ),
    }


def build_product_data(product):

    inventory = extract_inventory(product)

    images = list(product.images.all())

    primary = next(
        (
            image for image in images
            if image.is_primary
        ),
        images[0] if images else None,
    )

    fabric = get_fabric(product.fabric)

    return {
        "id": product.pk,
        "name": product.name,
        "slug": product.slug,
        "sku": product.sku,

        "category": product.category.name,

        "description": product.description,

        "gender": product.gender,
        "clothing_type": product.clothing_type,
        "fabric": product.fabric,
        "fit": product.fit,
        "season": product.season,
        "care_instructions": product.care_instructions,

        "price": str(product.price),

        "discount_price": (
            str(product.discount_price)
            if product.discount_price is not None
            else None
        ),

        "base_final_price": str(product.final_price),

        "final_price": (
            inventory["minimum_price"]
            if inventory["minimum_price"] is not None
            else str(product.final_price)
        ),

        "currency": "PKR",

        "average_rating": (
            round(float(product.average_rating), 2)
            if product.average_rating is not None
            else None
        ),

        "review_count": product.review_count,

        "image": (
            primary.image.url
            if primary and primary.image
            else None
        ),

        "fabric_information": fabric,

        **inventory,
    }


def load_comparison_products(product_ids):

    ids = validate_product_ids(product_ids)

    products = {
        product.pk: product
        for product in comparison_queryset().filter(
            pk__in=ids
        )
    }

    if len(products) != len(ids):
        raise ValueError(
            "One or more products are unavailable."
        )

    return [
        build_product_data(products[product_id])
        for product_id in ids
    ]


def compare_catalog_products(
    *,
    product_ids,
    preferences=None,
    temperature=None,
):

    products = load_comparison_products(product_ids)

    result = compare_products(
        products=products,
        preferences=preferences,
        temperature=temperature,
    )

    rated_products = [
        item for item in result["products"]
        if (
            item["average_rating"] is not None
            and item["review_count"] > 0
        )
    ]

    highest_rating = max(
        (
            item["average_rating"]
            for item in rated_products
        ),
        default=None,
    )

    highest_rating_ids = [
        item["id"]
        for item in rated_products
        if item["average_rating"] == highest_rating
    ]

    highest_stock = max(
        item["available_stock"]
        for item in result["products"]
    )

    result["highlights"].update({

        "highest_rating": highest_rating,

        "highest_rating_ids": highest_rating_ids,

        "highest_stock": highest_stock,

        "highest_stock_ids": [
            item["id"]
            for item in result["products"]
            if highest_stock > 0
            and item["available_stock"] == highest_stock
        ],

    })

    result["statistics"] = {

        "total_available_units": sum(
            item["available_stock"]
            for item in result["products"]
        ),

        "total_approved_reviews": sum(
            item["review_count"]
            for item in result["products"]
        ),

        "in_stock_products": sum(
            1 for item in result["products"]
            if item["in_stock"]
        ),

        "different_fabrics": sorted({
            item["fabric"]
            for item in result["products"]
            if item["fabric"]
        }),

    }

    return result
