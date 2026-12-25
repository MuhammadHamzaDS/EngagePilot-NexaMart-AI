
from django.db.models import Q

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import (
    IsAuthenticated,
    BasePermission,
)
from rest_framework.throttling import UserRateThrottle
from rest_framework.pagination import PageNumberPagination
from rest_framework.exceptions import (
    ValidationError,
    PermissionDenied,
)

from apps.fabric_intelligence.weather import CITIES

from .engine import (
    catalog_queryset,
    product_snapshot,
)

from .intelligence import (
    generate_smart_outfits,
    OCCASIONS,
)

from .serializers import (
    OutfitRecommendationSerializer,
)


class IsOutfitCustomer(BasePermission):

    message = "Customer account required."

    def has_permission(self, request, view):

        return (
            request.user.is_authenticated
            and str(
                getattr(request.user, "role", "")
            ).upper() == "CUSTOMER"
        )


class OutfitThrottle(UserRateThrottle):
    scope = "outfit_recommender"
    rate = "30/minute"


class OutfitGenerationThrottle(UserRateThrottle):
    scope = "outfit_generation"
    rate = "12/minute"


class OutfitPagination(PageNumberPagination):

    page_size = 24
    page_size_query_param = "page_size"
    max_page_size = 60


class OutfitBaseView(APIView):

    permission_classes = [
        IsAuthenticated,
        IsOutfitCustomer,
    ]

    throttle_classes = [
        OutfitThrottle,
    ]

    def finalize_response(
        self,
        request,
        response,
        *args,
        **kwargs,
    ):

        response = super().finalize_response(
            request,
            response,
            *args,
            **kwargs,
        )

        response["Cache-Control"] = (
            "private, no-store"
        )

        return response


class OutfitConfigView(OutfitBaseView):

    def get(self, request):

        return Response({
            "success": True,
            "title": "Complete My Look",
            "currency": "PKR",

            "occasions": [
                {
                    "value": name,
                    "label": name.replace(
                        "_", " "
                    ).title(),
                }
                for name in OCCASIONS
            ],

            "cities": sorted(
                str(city) for city in CITIES
            ),

            "collections": [
                "MEN",
                "WOMEN",
                "KIDS",
                "UNISEX",
            ],

            "temperature": {
                "minimum": -50,
                "maximum": 60,
                "unit": "C",
            },

            "maximum_looks": 5,

            "features": {
                "color_matching": True,
                "live_stock": True,
                "weather": True,
                "personalization": True,
                "budget": True,
                "occasion_matching": True,
                "alternative_looks": True,
            },
        })


class OutfitProductView(OutfitBaseView):

    def get(self, request):

        queryset = catalog_queryset()

        gender = request.query_params.get(
            "gender", ""
        ).strip().upper()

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

            if gender in ("MEN", "WOMEN"):

                queryset = queryset.filter(
                    Q(gender=gender)
                    | Q(gender="UNISEX")
                )

            else:

                queryset = queryset.filter(
                    gender=gender
                )

        if len(search) > 100:

            raise ValidationError({
                "search": "Search is too long."
            })

        if search:

            queryset = queryset.filter(
                Q(name__icontains=search)
                | Q(sku__icontains=search)
                | Q(fabric__icontains=search)
            )

        queryset = queryset.exclude(
            gender=""
        )

        products = []

        for product in queryset:

            item = product_snapshot(product)

            if item is None:
                continue

            if item.get("image"):

                item["image"] = (
                    request.build_absolute_uri(
                        item["image"]
                    )
                )

            products.append(item)

        paginator = OutfitPagination()

        page = paginator.paginate_queryset(
            products,
            request,
            view=self,
        )

        return paginator.get_paginated_response(
            page
        )


class OutfitRecommendationView(OutfitBaseView):

    throttle_classes = [
        OutfitGenerationThrottle,
    ]

    def post(self, request):

        serializer = OutfitRecommendationSerializer(
            data=request.data
        )

        serializer.is_valid(
            raise_exception=True
        )

        data = serializer.validated_data

        try:

            result = generate_smart_outfits(
                user=request.user,
                **data,
            )

        except PermissionError as exc:

            raise PermissionDenied(
                str(exc)
            ) from exc

        except ValueError as exc:

            raise ValidationError({
                "detail": str(exc)
            }) from exc

        def prepare_image(item):

            if not isinstance(item, dict):
                return

            image = item.get("image")

            if image:
                item["image"] = (
                    request.build_absolute_uri(
                        image
                    )
                )

        prepare_image(
            result.get("base_product")
        )

        for look in result.get("looks", []):

            for item in look.get("items", []):
                prepare_image(item)

        for group in result.get(
            "available_groups", {}
        ).values():

            for item in group:
                prepare_image(item)

        return Response(result)
