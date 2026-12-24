from .chart_policy import chart_filter, DEMO_SOURCE
from django.db.models import Prefetch

from apps.products.models import Product
from apps.variants.models import (
    ProductVariantOption,
)
from apps.fashion_profile.models import FashionProfile

from .models import ProductSizeChart
from .engine import (
    FIELDS,
    normalize_measurements,
    recommend_size,
)


def get_customer_measurements(user):

    if (
        not user
        or not user.is_authenticated
        or user.role != "CUSTOMER"
    ):
        raise ValueError("Customer authentication required.")

    profile = FashionProfile.objects.filter(
        user=user
    ).first()

    if not profile:
        return {}, ""

    if not profile.personalization_enabled:
        return {}, ""

    measurements = {}

    for field in FIELDS:

        value = getattr(
            profile,
            f"{field}_cm",
            None,
        )

        if value is not None:
            measurements[field] = value

    return measurements, profile.preferred_fit


def get_size_inventory(product, color=""):

    inventory = {}

    color = str(color or "").strip().casefold()

    options = ProductVariantOption.objects.select_related(
        "attribute",
        "value",
    )

    variants = product.variants.filter(
        is_active=True
    ).prefetch_related(
        Prefetch("options", queryset=options)
    )

    for variant in variants:

        size = None
        color_name = ""
        color_slug = ""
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
                color_name = option.value.value.strip()
                color_slug = option.value.slug
                color_code = option.value.color_code

        if not valid or not size:
            continue

        if color and color not in (
            color_name.casefold(),
            color_slug.casefold(),
        ):
            continue

        if size not in inventory:
            inventory[size] = {
                "size": size,
                "stock": 0,
                "in_stock": False,
                "variants": [],
            }

        inventory[size]["stock"] += variant.stock

        inventory[size]["variants"].append({
            "variant_id": variant.pk,
            "sku": variant.sku,
            "color": color_name,
            "color_code": color_code,
            "stock": variant.stock,
            "in_stock": variant.stock > 0,
            "price": str(variant.final_price),
        })

        inventory[size]["in_stock"] = (
            inventory[size]["stock"] > 0
        )

    return inventory


def find_product_size(
    *,
    user,
    product_slug,
    measurements=None,
    unit="cm",
    use_profile=False,
    preferred_fit="",
    color="",
):

    if (
        not user
        or not user.is_authenticated
        or user.role != "CUSTOMER"
    ):
        raise ValueError("Customer authentication required.")

    if not isinstance(use_profile, bool):
        raise ValueError("Invalid profile selection.")

    product = Product.objects.filter(
        slug=product_slug,
        is_active=True,
        category__is_active=True,
    ).first()

    if not product:
        raise ValueError("Product unavailable.")

    profile_measurements = {}
    profile_fit = ""

    if use_profile:
        profile_measurements, profile_fit = (
            get_customer_measurements(user)
        )

    manual = normalize_measurements(
        measurements if measurements is not None else {},
        unit,
    )

    combined = {
        **profile_measurements,
        **manual,
    }

    fit = str(
        preferred_fit or profile_fit or ""
    ).strip().upper()

    if fit and fit not in FashionProfile.Fit.values:
        raise ValueError("Invalid fit preference.")

    charts = ProductSizeChart.objects.filter(
        chart_filter(),
        product=product,
        is_active=True,
        size__is_active=True,
        size__attribute__is_active=True,
        size__attribute__slug="size",
    ).select_related("size")

    inventory = get_size_inventory(
        product,
        color=color,
    )

    result = recommend_size(
        charts=charts,
        measurements=combined,
        unit="cm",
    )

    recommended = result["recommended_size"]

    matching_sizes = []

    if recommended:
        matching_sizes = [
            recommended,
            *result["alternative_sizes"],
        ]

    available_matches = [
        size for size in matching_sizes
        if inventory.get(
            size.strip().upper(), {}
        ).get("in_stock", False)
    ]

    recommended_inventory = None

    if recommended:
        recommended_inventory = inventory.get(
            recommended.strip().upper()
        )

    fit_note = ""

    if fit and product.fit and fit != product.fit:
        fit_note = (
            f"You prefer {fit.lower()} fit. "
            f"This product is designed for "
            f"{product.fit.lower()} fit."
        )

    if recommended and not recommended_inventory:
        availability = "variant_unavailable"
    elif recommended and recommended_inventory["in_stock"]:
        availability = "in_stock"
    elif recommended:
        availability = "out_of_stock"
    else:
        availability = "not_determined"

    if profile_measurements and manual:
        source = "profile_and_manual"
    elif profile_measurements:
        source = "fashion_profile"
    elif manual:
        source = "manual"
    else:
        source = "none"

    return {
        "success": True,

        "product": {
            "id": product.pk,
            "name": product.name,
            "slug": product.slug,
            "gender": product.gender,
            "clothing_type": product.clothing_type,
            "fabric": product.fabric,
            "fit": product.fit,
        },

        "measurement_source": source,

        "preferred_fit": fit,
        "fit_note": fit_note,

        "recommendation": result,

        "availability": availability,

        "recommended_inventory": recommended_inventory,

        "available_matching_sizes": available_matches,

        "available_sizes": [
            size for size, data in inventory.items()
            if data["in_stock"]
        ],

        "inventory": inventory,

        "selected_color": color,

        "verified_chart_count": sum(
            1 for chart in charts if chart.is_verified
        ),

        "usable_chart_count": len(charts),

        "demo_mode": any(
            chart.source == DEMO_SOURCE
            and not chart.is_verified
            for chart in charts
        ),

        "chart_notice": (
            "Illustrative demo measurements. Confirm sizing before purchase."
            if any(
                chart.source == DEMO_SOURCE
                and not chart.is_verified
                for chart in charts
            )
            else "Verified product size chart."
            if charts
            else "Size chart unavailable."
        ),

        "profile_measurements_used": sorted(
            set(profile_measurements) - set(manual)
        ),
    }
