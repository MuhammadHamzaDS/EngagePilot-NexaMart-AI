
from decimal import Decimal

from rest_framework import serializers
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.throttling import UserRateThrottle
from rest_framework.exceptions import PermissionDenied

from apps.fabric_intelligence.weather import (
    CITIES,
    get_live_weather,
    WeatherUnavailable,
)

from .image_views import WardrobeCustomerPermission

from .shopping import (
    recommend_shopping,
    SUPPORTED_ROLES,
)


class ShoppingThrottle(UserRateThrottle):
    scope = "wardrobe_shopping"
    rate = "20/minute"


class ShoppingSerializer(serializers.Serializer):

    item_id = serializers.IntegerField(
        required=False,
        allow_null=True,
        min_value=1,
        max_value=9223372036854775807,
    )

    category = serializers.ChoiceField(
        choices=sorted(SUPPORTED_ROLES),
        required=False,
        allow_null=True,
    )

    gender = serializers.ChoiceField(
        choices=["MEN","WOMEN","KIDS","UNISEX"],
        required=False,
        allow_null=True,
    )

    budget = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=Decimal("0.01"),
        required=False,
        allow_null=True,
    )

    size = serializers.CharField(
        required=False,
        allow_blank=True,
        allow_null=True,
        max_length=30,
    )

    temperature = serializers.DecimalField(
        max_digits=4,
        decimal_places=1,
        min_value=Decimal("-50"),
        max_value=Decimal("60"),
        required=False,
        allow_null=True,
    )

    city = serializers.CharField(
        required=False,
        allow_blank=True,
        allow_null=True,
        max_length=100,
    )

    use_profile = serializers.BooleanField(
        default=False,
    )

    limit = serializers.IntegerField(
        min_value=1,
        max_value=10,
        default=5,
    )

    def validate_city(self,value):

        if not value:
            return None

        cities = {
            str(city).strip().casefold():str(city)
            for city in CITIES
        }

        normalized = value.strip().casefold()

        if normalized not in cities:
            raise serializers.ValidationError(
                "Unsupported city."
            )

        return cities[normalized]

    def validate(self,attrs):

        if (
            attrs.get("city")
            and attrs.get("temperature") is not None
        ):
            raise serializers.ValidationError(
                "Choose live city weather or manual temperature."
            )

        if attrs.get("size") and not attrs.get("category"):
            raise serializers.ValidationError({
                "category":
                    "Select a category when filtering by size."
            })

        return attrs


class ShoppingBaseView(APIView):

    permission_classes = [
        IsAuthenticated,
        WardrobeCustomerPermission,
    ]

    throttle_classes = [ShoppingThrottle]

    def finalize_response(
        self,
        request,
        response,
        *args,
        **kwargs
    ):
        response = super().finalize_response(
            request,
            response,
            *args,
            **kwargs
        )

        response["Cache-Control"] = "private, no-store"

        return response


class ShoppingConfigView(ShoppingBaseView):

    def get(self,request):

        categories = [
            {
                "value":role,
                "label":role.replace("_"," ").title(),
            }
            for role in sorted(SUPPORTED_ROLES)
        ]

        return Response({
            "success":True,
            "categories":categories,
            "collections":[
                {"value":"MEN","label":"Men"},
                {"value":"WOMEN","label":"Women"},
                {"value":"KIDS","label":"Kids"},
                {"value":"UNISEX","label":"Unisex"},
            ],
            "cities":list(CITIES),
            "currency":"PKR",
            "budget_type":"maximum_per_product",
            "maximum_results_per_category":10,
            "temperature_min":-50,
            "temperature_max":60,
            "profile_supported":True,
            "live_weather_supported":True,
        })


class ShoppingRecommendationView(ShoppingBaseView):

    def post(self,request):

        serializer = ShoppingSerializer(
            data=request.data,
        )

        serializer.is_valid(
            raise_exception=True
        )

        data = dict(serializer.validated_data)

        city = data.pop("city",None)

        weather = None

        if city:
            try:
                weather = get_live_weather(city)

                temperature = weather.get("temperature")

                if temperature is None:
                    return Response({
                        "success":False,
                        "error":"Weather temperature unavailable."
                    },status=503)

                data["temperature"] = temperature

            except WeatherUnavailable:
                return Response({
                    "success":False,
                    "error":(
                        "Live weather is unavailable. "
                        "Try manual temperature."
                    )
                },status=503)

        elif data.get("temperature") is not None:

            weather = {
                "mode":"manual",
                "temperature":float(data["temperature"]),
                "city":None,
                "source":"Manual input",
            }

        try:
            result = recommend_shopping(
                user=request.user,
                **data,
            )

        except PermissionError as exc:
            raise PermissionDenied(str(exc)) from exc

        except ValueError as exc:
            raise serializers.ValidationError({
                "detail":str(exc)
            }) from exc

        result["weather"] = weather

        result["requested_collection"] = data.get("gender")

        result["requested_category"] = data.get("category")

        return Response(result)
