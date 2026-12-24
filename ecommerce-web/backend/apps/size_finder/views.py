from .chart_policy import chart_filter, DEMO_SOURCE, demo_enabled
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.throttling import UserRateThrottle
from rest_framework.exceptions import ValidationError

from django.shortcuts import get_object_or_404
from django.db.models import Count, Q

from apps.products.models import Product
from apps.fashion_profile.views import IsCustomer

from .models import ProductSizeChart
from .serializers import SizeRecommendationSerializer
from .services import find_product_size, get_size_inventory
from .engine import FIELDS


class SizeFinderThrottle(UserRateThrottle):
    scope = "size_finder"
    rate = "60/minute"


class SizeFinderBaseView(APIView):

    permission_classes = [
        IsAuthenticated,
        IsCustomer,
    ]

    throttle_classes = [
        SizeFinderThrottle,
    ]

    def finalize_response(
        self, request, response, *args, **kwargs
    ):
        response = super().finalize_response(
            request, response, *args, **kwargs
        )

        response["Cache-Control"] = "private, no-store"

        return response


class SizeRecommendationView(SizeFinderBaseView):

    def post(self, request):

        serializer = SizeRecommendationSerializer(
            data=request.data
        )

        serializer.is_valid(raise_exception=True)

        try:
            result = find_product_size(
                user=request.user,
                **serializer.validated_data,
            )

        except ValueError as exc:
            raise ValidationError({
                "detail": str(exc)
            }) from exc

        return Response(result)


class SizeFinderProductsView(SizeFinderBaseView):

    def get(self, request):

        products = Product.objects.filter(
            is_active=True,
            category__is_active=True,
            gender__in=[
                "MEN",
                "WOMEN",
                "KIDS",
                "UNISEX",
            ],
        ).annotate(
            usable_chart_count=Count(
                "size_charts",
                filter=(
                    chart_filter("size_charts__")
                    & Q(
                        size_charts__is_active=True,
                        size_charts__size__is_active=True,
                        size_charts__size__attribute__is_active=True,
                        size_charts__size__attribute__slug="size",
                    )
                ),
                distinct=True,
            ),
            verified_chart_count=Count(
                "size_charts",
                filter=Q(
                    size_charts__is_verified=True,
                    size_charts__is_active=True,
                    size_charts__size__is_active=True,
                    size_charts__size__attribute__is_active=True,
                    size_charts__size__attribute__slug="size",
                ),
                distinct=True,
            )
        ).prefetch_related(
            "images"
        ).order_by("name")

        gender = request.query_params.get(
            "gender", ""
        ).upper()

        if gender:

            if gender not in Product.Gender.values:
                raise ValidationError({
                    "gender": "Invalid collection."
                })

            products = products.filter(
                Q(gender=gender)
                | Q(gender="UNISEX")
            )

        results = []

        for product in products:

            images = list(product.images.all())
            image = images[0] if images else None

            results.append({
                "id": product.pk,
                "name": product.name,
                "slug": product.slug,
                "gender": product.gender,
                "clothing_type": product.clothing_type,
                "fit": product.fit,
                "fabric": product.fabric,
                "price": str(product.final_price),
                "image": (
                    request.build_absolute_uri(image.image.url)
                    if image and image.image
                    else None
                ),
                "verified_chart_count": (
                    product.verified_chart_count
                ),
                "demo_mode": (
                    product.usable_chart_count
                    > product.verified_chart_count
                ),
                "usable_chart_count": product.usable_chart_count,
                "size_finder_available": (
                    product.usable_chart_count > 0
                ),
            })

        return Response({
            "success": True,
            "count": len(results),
            "products": results,
        })


class ProductSizeChartView(SizeFinderBaseView):

    def get(self, request, slug):

        product = get_object_or_404(
            Product,
            slug=slug,
            is_active=True,
            category__is_active=True,
        )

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
            color=request.query_params.get("color", ""),
        )

        rows = []

        for chart in charts:

            measurements = {}

            for field in FIELDS:

                minimum = getattr(
                    chart, f"{field}_min_cm"
                )

                maximum = getattr(
                    chart, f"{field}_max_cm"
                )

                if minimum is not None and maximum is not None:
                    measurements[field] = {
                        "min": float(minimum),
                        "max": float(maximum),
                    }

            size = chart.size.value.strip().upper()

            rows.append({
                "size": size,
                "measurements": measurements,
                "in_stock": inventory.get(
                    size, {}
                ).get("in_stock", False),
                "stock": inventory.get(
                    size, {}
                ).get("stock", 0),
            })

        return Response({
            "success": True,
            "product": product.name,
            "slug": product.slug,
            "unit": "cm",
            "chart_available": bool(rows),
            "demo_mode": any(
                chart.source == DEMO_SOURCE
                and not chart.is_verified
                for chart in charts
            ),
            "size_chart": rows,
            "inventory": inventory,
        })
