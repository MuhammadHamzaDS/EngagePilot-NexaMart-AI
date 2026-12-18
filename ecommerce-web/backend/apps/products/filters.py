from django_filters import rest_framework as filters

from .models import Product


class ProductFilter(filters.FilterSet):

    fashion_only = filters.BooleanFilter(
        method="filter_fashion_only",
    )

    def filter_fashion_only(self, queryset, name, value):
        if value is True:
            return queryset.filter(
                gender__in=["MEN", "WOMEN", "KIDS", "UNISEX"]
            )

        return queryset


    gender = filters.CharFilter(lookup_expr="iexact")
    clothing_type = filters.CharFilter(lookup_expr="iexact")
    fabric = filters.CharFilter(lookup_expr="icontains")
    fit = filters.CharFilter(lookup_expr="iexact")
    season = filters.CharFilter(lookup_expr="iexact")

    category = filters.CharFilter(
        field_name="category__slug",
        lookup_expr="iexact",
    )

    min_price = filters.NumberFilter(
        field_name="price",
        lookup_expr="gte",
    )

    max_price = filters.NumberFilter(
        field_name="price",
        lookup_expr="lte",
    )

    in_stock = filters.BooleanFilter(
        method="filter_in_stock",
    )

    class Meta:
        model = Product
        fields = [
            "category",
            "is_active",
            "is_featured",
        ]

    def filter_in_stock(self, queryset, name, value):
        from django.db.models import Exists, OuterRef, Q
        from apps.variants.models import ProductVariant

        if value is None:
            return queryset

        variants = ProductVariant.objects.filter(
            product_id=OuterRef("pk")
        )

        queryset = queryset.annotate(
            catalog_has_variants=Exists(variants),
            catalog_variant_in_stock=Exists(
                variants.filter(
                    is_active=True,
                    stock__gt=0,
                )
            ),
        )

        available = (
            Q(catalog_variant_in_stock=True)
            |
            Q(catalog_has_variants=False, stock__gt=0)
        )

        if value is True:
            return queryset.filter(available)

        return queryset.exclude(available)