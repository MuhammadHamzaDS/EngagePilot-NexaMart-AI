from rest_framework import serializers

from apps.fashion_profile.models import FashionProfile
from .engine import FIELDS


class SizeRecommendationSerializer(serializers.Serializer):

    product_slug = serializers.SlugField(max_length=280)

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

    use_profile = serializers.BooleanField(
        default=False,
    )

    preferred_fit = serializers.ChoiceField(
        choices=FashionProfile.Fit.choices,
        required=False,
        allow_blank=True,
        default="",
    )

    color = serializers.CharField(
        max_length=100,
        required=False,
        allow_blank=True,
        default="",
    )

    def validate_measurements(self, value):
        unknown = set(value) - set(FIELDS)

        if unknown:
            raise serializers.ValidationError(
                "Unsupported measurement fields."
            )

        return value
