from rest_framework import serializers

from .weather import resolve_city
from .engine import get_fabric
from .library import FABRICS


class FabricRecommendationSerializer(serializers.Serializer):

    city = serializers.CharField(
        max_length=100,
        required=False,
        allow_blank=True,
        default="",
    )

    temperature = serializers.FloatField(
        min_value=-50,
        max_value=60,
        required=False,
        allow_null=True,
        default=None,
    )

    season = serializers.ChoiceField(
        choices=["SUMMER", "WINTER", "ALL_SEASON"],
        required=False,
        allow_blank=True,
        default="",
    )

    occasion = serializers.CharField(
        max_length=60,
        required=False,
        allow_blank=True,
        default="",
    )

    collection = serializers.ChoiceField(
        choices=["MEN", "WOMEN", "KIDS", "UNISEX"],
        required=False,
        allow_blank=True,
        default="",
    )

    clothing_type = serializers.ChoiceField(
        choices=["EASTERN", "WESTERN", "BOTH", "OTHER"],
        required=False,
        allow_blank=True,
        default="",
    )

    preferred_fit = serializers.ChoiceField(
        choices=["REGULAR", "SLIM", "RELAXED", "OVERSIZED"],
        required=False,
        allow_blank=True,
        default="",
    )

    fabric = serializers.CharField(
        max_length=100,
        required=False,
        allow_blank=True,
        default="",
    )

    use_profile = serializers.BooleanField(default=False)

    minimum_budget = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=0,
        required=False,
        allow_null=True,
        default=None,
    )

    maximum_budget = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=0,
        required=False,
        allow_null=True,
        default=None,
    )

    def validate_city(self, value):

        if not value:
            return ""

        try:
            return resolve_city(value)
        except ValueError as exc:
            raise serializers.ValidationError(str(exc))

    def validate_fabric(self, value):

        if value and not get_fabric(value):
            raise serializers.ValidationError(
                "Unknown fabric."
            )

        return value

    def validate_occasion(self, value):

        if not value:
            return ""

        supported = {
            occasion.casefold(): occasion
            for fabric in FABRICS
            for occasion in fabric["occasions"]
        }

        if value.casefold() not in supported:
            raise serializers.ValidationError(
                "Unsupported occasion."
            )

        return supported[value.casefold()]

    def validate(self, attrs):

        low = attrs.get("minimum_budget")
        high = attrs.get("maximum_budget")

        if low is not None and high is not None and low > high:
            raise serializers.ValidationError({
                "maximum_budget": "Invalid budget range."
            })

        return attrs


class FabricComparisonSerializer(serializers.Serializer):

    first = serializers.CharField(max_length=100)
    second = serializers.CharField(max_length=100)
