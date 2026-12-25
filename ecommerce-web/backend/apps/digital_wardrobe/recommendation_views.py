from apps.fabric_intelligence.weather import CITIES
from apps.outfit_recommender.intelligence import OCCASIONS


from rest_framework import serializers

from rest_framework.views import APIView

from rest_framework.response import Response

from rest_framework.permissions import IsAuthenticated

from rest_framework.throttling import UserRateThrottle

from rest_framework.exceptions import PermissionDenied

from .image_views import WardrobeCustomerPermission

from .recommendations import (
    generate_wardrobe_outfits,
)


class RecommendationThrottle(UserRateThrottle):

    scope = "wardrobe_recommendations"
    rate = "20/minute"


class RecommendationSerializer(
    serializers.Serializer
):

    item_id = serializers.IntegerField(
        required=False,
        allow_null=True,
        min_value=1,
        max_value=9223372036854775807,
    )

    limit = serializers.IntegerField(
        min_value=1,
        max_value=5,
        default=3,
    )

    prefer_favorites = serializers.BooleanField(
        default=True
    )

    avoid_recent = serializers.BooleanField(
        default=True
    )

    include_accessories = serializers.BooleanField(
        default=True
    )

    occasion = serializers.ChoiceField(
        choices=list(OCCASIONS),
        required=False,
        allow_null=True,
    )

    city = serializers.CharField(
        required=False,
        allow_null=True,
        allow_blank=True,
        max_length=100,
    )

    temperature = serializers.DecimalField(
        required=False,
        allow_null=True,
        max_digits=4,
        decimal_places=1,
        min_value=-50,
        max_value=60,
    )

    def validate_city(self, value):

        if not value:
            return None

        cities = {
            str(city).strip().casefold(): str(city)
            for city in CITIES
        }

        normalized = value.strip().casefold()

        if normalized not in cities:

            raise serializers.ValidationError(
                "Unsupported city."
            )

        return cities[normalized]


class WardrobeRecommendationView(APIView):

    permission_classes = [
        IsAuthenticated,
        WardrobeCustomerPermission,
    ]

    throttle_classes = [
        RecommendationThrottle,
    ]

    def post(self, request):

        serializer = RecommendationSerializer(
            data=request.data,
        )

        serializer.is_valid(
            raise_exception=True
        )

        try:

            result = generate_wardrobe_outfits(
                user=request.user,
                **serializer.validated_data,
            )

        except PermissionError as exc:

            raise PermissionDenied(
                str(exc)
            ) from exc

        except ValueError as exc:

            raise serializers.ValidationError({
                "detail": str(exc)
            }) from exc

        response = Response(result)

        response["Cache-Control"] = (
            "private, no-store"
        )

        return response
