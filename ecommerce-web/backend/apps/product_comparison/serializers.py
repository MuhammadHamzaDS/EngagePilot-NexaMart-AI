from rest_framework import serializers

from apps.fabric_intelligence.weather import resolve_city
from apps.size_finder.engine import normalize_measurements


class ProductComparisonSerializer(serializers.Serializer):

    product_ids = serializers.ListField(
        child=serializers.IntegerField(
            min_value=1,
            max_value=9223372036854775807,
        ),
        min_length=2,
        max_length=4,
    )

    use_profile = serializers.BooleanField(
        default=False,
    )

    measurements = serializers.DictField(
        child=serializers.DecimalField(
            max_digits=7,
            decimal_places=2,
            min_value=0,
        ),
        required=False,
        default=dict,
    )

    unit = serializers.ChoiceField(
        choices=["cm", "in"],
        default="cm",
    )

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

    def validate_product_ids(self, value):

        if len(value) != len(set(value)):
            raise serializers.ValidationError(
                "Duplicate products are not allowed."
            )

        return value

    def validate_city(self, value):

        if not value:
            return ""

        try:
            return resolve_city(value)
        except ValueError as exc:
            raise serializers.ValidationError(str(exc))

    def validate(self, attrs):

        minimum = attrs.get("minimum_budget")
        maximum = attrs.get("maximum_budget")

        if (
            minimum is not None
            and maximum is not None
            and minimum > maximum
        ):
            raise serializers.ValidationError({
                "maximum_budget": "Invalid budget range."
            })

        try:
            normalize_measurements(
                attrs.get("measurements", {}),
                attrs.get("unit", "cm"),
            )
        except ValueError as exc:
            raise serializers.ValidationError({
                "measurements": str(exc)
            })

        return attrs
