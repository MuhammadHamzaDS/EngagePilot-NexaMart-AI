from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.throttling import UserRateThrottle
from rest_framework.exceptions import ValidationError, NotFound

from apps.fashion_profile.views import IsCustomer

from .library import FABRICS, DISCLAIMER

from .engine import (
    compare_fabrics,
    get_fabric,
)

from .services import (
    personalized_fabric_recommendations,
)

from .weather import (
    CITIES,
    get_live_weather,
    weather_fabric_recommendations,
    WeatherUnavailable,
)

from .serializers import (
    FabricRecommendationSerializer,
    FabricComparisonSerializer,
)


class FabricThrottle(UserRateThrottle):
    scope = "fabric_intelligence"
    rate = "60/minute"


class WeatherThrottle(UserRateThrottle):
    scope = "fabric_weather"
    rate = "15/minute"


class FabricBaseView(APIView):

    permission_classes = [
        IsAuthenticated,
        IsCustomer,
    ]

    throttle_classes = [FabricThrottle]

    def finalize_response(
        self, request, response, *args, **kwargs
    ):

        response = super().finalize_response(
            request, response, *args, **kwargs
        )

        response["Cache-Control"] = "private, no-store"

        return response


class FabricListView(FabricBaseView):

    def get(self, request):

        occasions = sorted({
            occasion
            for fabric in FABRICS
            for occasion in fabric["occasions"]
        })

        return Response({
            "success": True,
            "count": len(FABRICS),
            "fabrics": FABRICS,
            "occasions": occasions,
            "notice": DISCLAIMER,
        })


class FabricDetailView(FabricBaseView):

    def get(self, request, name):

        fabric = get_fabric(name)

        if not fabric:
            raise NotFound("Fabric not found.")

        return Response({
            "success": True,
            "fabric": fabric,
            "notice": DISCLAIMER,
        })


class FabricCitiesView(FabricBaseView):

    def get(self, request):

        return Response({
            "success": True,
            "country": "Pakistan",
            "count": len(CITIES),
            "cities": sorted(CITIES.keys()),
        })


class FabricWeatherView(FabricBaseView):

    throttle_classes = [WeatherThrottle]

    def get(self, request):

        city = request.query_params.get("city", "")

        try:

            weather = get_live_weather(city)

        except ValueError as exc:

            raise ValidationError({
                "city": str(exc)
            })

        except WeatherUnavailable as exc:

            return Response({
                "success": False,
                "error": str(exc),
                "manual_temperature_available": True,
            }, status=503)

        return Response({
            "success": True,
            "weather": weather,
        })


class FabricCompareView(FabricBaseView):

    def post(self, request):

        serializer = FabricComparisonSerializer(
            data=request.data
        )

        serializer.is_valid(raise_exception=True)

        try:

            result = compare_fabrics(
                **serializer.validated_data
            )

        except ValueError as exc:

            raise ValidationError({
                "detail": str(exc)
            })

        return Response({
            "success": True,
            **result,
        })


class FabricRecommendView(FabricBaseView):

    throttle_classes = [
        FabricThrottle,
        WeatherThrottle,
    ]

    def post(self, request):

        serializer = FabricRecommendationSerializer(
            data=request.data
        )

        serializer.is_valid(raise_exception=True)

        values = dict(serializer.validated_data)

        try:

            if (
                values.get("city")
                or values.get("temperature") is not None
            ):

                result = weather_fabric_recommendations(
                    user=request.user,
                    **values,
                )

            else:

                values.pop("city", None)

                result = personalized_fabric_recommendations(
                    user=request.user,
                    **values,
                )

                result["weather"] = None
                result["weather_guidance"] = []

        except WeatherUnavailable as exc:

            return Response({
                "success": False,
                "error": str(exc),
                "manual_temperature_available": True,
            }, status=503)

        except ValueError as exc:

            raise ValidationError({
                "detail": str(exc)
            })

        for product in result.get("products", []):

            if product.get("image"):
                product["image"] = request.build_absolute_uri(
                    product["image"]
                )

        return Response(result)
