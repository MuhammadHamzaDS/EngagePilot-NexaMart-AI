from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.throttling import UserRateThrottle
from rest_framework.exceptions import ValidationError
from rest_framework.pagination import PageNumberPagination

from apps.fashion_profile.views import IsCustomer
from apps.fabric_intelligence.weather import CITIES

from .engine import WEIGHTS
from .services import comparison_queryset, build_product_data
from .personalization import personalized_comparison
from .serializers import ProductComparisonSerializer


class ComparisonThrottle(UserRateThrottle):
    scope = "product_comparison"
    rate = "30/minute"


class ComparisonPagination(PageNumberPagination):
    page_size = 24
    page_size_query_param = "page_size"
    max_page_size = 48


class ComparisonBaseView(APIView):

    permission_classes = [
        IsAuthenticated,
        IsCustomer,
    ]

    throttle_classes = [ComparisonThrottle]

    def finalize_response(
        self, request, response, *args, **kwargs
    ):

        response = super().finalize_response(
            request, response, *args, **kwargs
        )

        response["Cache-Control"] = "private, no-store"

        return response


class ProductComparisonView(ComparisonBaseView):

    def post(self, request):

        serializer = ProductComparisonSerializer(
            data=request.data
        )

        serializer.is_valid(raise_exception=True)

        try:

            result = personalized_comparison(
                user=request.user,
                **serializer.validated_data,
            )

        except ValueError as exc:

            raise ValidationError({
                "detail": str(exc)
            })

        for product in result["products"]:

            if product.get("image"):
                product["image"] = request.build_absolute_uri(
                    product["image"]
                )

        return Response(result)


class ComparisonProductsView(ComparisonBaseView):

    def get(self, request):

        queryset = comparison_queryset().filter(
            gender__in=[
                "MEN",
                "WOMEN",
                "KIDS",
                "UNISEX",
            ]
        ).order_by("name", "pk")

        gender = request.query_params.get(
            "gender", ""
        ).upper()

        search = request.query_params.get(
            "search", ""
        ).strip()

        if gender:

            if gender not in (
                "MEN",
                "WOMEN",
                "KIDS",
                "UNISEX",
            ):
                raise ValidationError({
                    "gender": "Invalid collection."
                })

            queryset = queryset.filter(gender=gender)

        if search:

            if len(search) > 100:
                raise ValidationError({
                    "search": "Search text is too long."
                })

            queryset = queryset.filter(
                name__icontains=search
            )

        paginator = ComparisonPagination()

        page = paginator.paginate_queryset(
            queryset,
            request,
            view=self,
        )

        products = []

        for product in page:

            data = build_product_data(product)

            products.append({
                "id": data["id"],
                "name": data["name"],
                "slug": data["slug"],
                "sku": data["sku"],
                "price": data["price"],
                "final_price": data["final_price"],
                "gender": data["gender"],
                "fabric": data["fabric"],
                "fit": data["fit"],
                "season": data["season"],
                "average_rating": data["average_rating"],
                "review_count": data["review_count"],
                "available_stock": data["available_stock"],
                "in_stock": data["in_stock"],
                "available_sizes": data["available_sizes"],
                "available_colors": data["available_colors"],
                "image": (
                    request.build_absolute_uri(data["image"])
                    if data.get("image")
                    else None
                ),
            })

        return paginator.get_paginated_response(products)


class ComparisonConfigView(ComparisonBaseView):

    def get(self, request):

        return Response({
            "success": True,
            "minimum_products": 2,
            "maximum_products": 4,
            "currency": "PKR",
            "measurement_units": ["cm", "in"],
            "cities": sorted(CITIES.keys()),
            "scoring_weights": WEIGHTS,
            "features": {
                "personalization": True,
                "live_weather": True,
                "smart_size_finder": True,
                "fabric_intelligence": True,
                "live_inventory": True,
                "approved_reviews": True,
                "budget_matching": True,
            },
        })
