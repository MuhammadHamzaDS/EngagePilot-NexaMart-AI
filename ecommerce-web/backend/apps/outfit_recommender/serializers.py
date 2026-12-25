
from rest_framework import serializers

from apps.fabric_intelligence.weather import CITIES

from .intelligence import OCCASIONS


class OutfitRecommendationSerializer(serializers.Serializer):

    product_id = serializers.IntegerField(
        min_value=1,
        max_value=9223372036854775807,
    )

    variant_id = serializers.IntegerField(
        required=False,
        allow_null=True,
        min_value=1,
        max_value=9223372036854775807,
    )

    occasion = serializers.ChoiceField(
        choices=list(OCCASIONS),
        required=False,
        allow_null=True,
    )

    maximum_budget = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=0,
        required=False,
        allow_null=True,
    )

    minimum_budget = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=0,
        required=False,
        allow_null=True,
    )

    city = serializers.CharField(
        required=False,
        allow_blank=True,
        allow_null=True,
        max_length=100,
    )

    temperature = serializers.DecimalField(
        max_digits=4,
        decimal_places=1,
        min_value=-50,
        max_value=60,
        required=False,
        allow_null=True,
    )

    use_profile = serializers.BooleanField(
        default=False,
    )

    limit = serializers.IntegerField(
        default=3,
        min_value=1,
        max_value=5,
    )

    def validate_city(self, value):

        if not value:
            return None

        city_map = {
            str(city).strip().casefold(): str(city)
            for city in CITIES
        }

        normalized = value.strip().casefold()

        if normalized not in city_map:
            raise serializers.ValidationError(
                "Select a supported city."
            )

        return city_map[normalized]

    def validate(self, attrs):

        minimum = attrs.get("minimum_budget")
        maximum = attrs.get("maximum_budget")

        if (
            minimum is not None
            and maximum is not None
            and minimum > maximum
        ):
            raise serializers.ValidationError({
                "maximum_budget": (
                    "Maximum budget must be greater "
                    "than or equal to minimum budget."
                )
            })

        return attrs
