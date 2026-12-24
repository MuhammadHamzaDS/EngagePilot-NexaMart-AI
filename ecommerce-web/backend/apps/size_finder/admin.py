from django.contrib import admin

from .models import ProductSizeChart


@admin.register(ProductSizeChart)
class ProductSizeChartAdmin(admin.ModelAdmin):

    list_display = [
        "product",
        "size",
        "chest_min_cm",
        "chest_max_cm",
        "waist_min_cm",
        "waist_max_cm",
        "is_verified",
        "is_active",
    ]

    list_filter = [
        "is_verified",
        "is_active",
        "product__gender",
        "product__clothing_type",
        "product__fit",
    ]

    search_fields = [
        "product__name",
        "product__sku",
        "size__value",
        "source",
    ]

    list_select_related = [
        "product",
        "size",
    ]

    readonly_fields = [
        "created_at",
        "updated_at",
    ]

    fieldsets = [
        ("Product Information", {
            "fields": (
                "product",
                "size",
            ),
        }),

        ("Body Measurements in Centimeters", {
            "fields": (
                ("height_min_cm", "height_max_cm"),
                ("chest_min_cm", "chest_max_cm"),
                ("waist_min_cm", "waist_max_cm"),
                ("hips_min_cm", "hips_max_cm"),
                ("shoulder_min_cm", "shoulder_max_cm"),
            ),
        }),

        ("Verification & Availability", {
            "fields": (
                "source",
                "notes",
                "is_verified",
                "is_active",
            ),
        }),

        ("History", {
            "fields": (
                "created_at",
                "updated_at",
            ),
        }),
    ]
