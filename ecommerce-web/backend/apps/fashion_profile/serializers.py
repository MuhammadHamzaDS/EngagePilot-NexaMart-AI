from rest_framework import serializers
from .models import FashionProfile


class FashionProfileSerializer(serializers.ModelSerializer):

    favorite_colors = serializers.ListField(
        child=serializers.CharField(max_length=50),
        max_length=30,
        required=False,
    )

    favorite_fabrics = serializers.ListField(
        child=serializers.CharField(max_length=60),
        max_length=30,
        required=False,
    )

    preferred_occasions = serializers.ListField(
        child=serializers.CharField(max_length=60),
        max_length=30,
        required=False,
    )

    style_preferences = serializers.ListField(
        child=serializers.CharField(max_length=60),
        max_length=30,
        required=False,
    )

    recommended_colors = serializers.ListField(
        child=serializers.CharField(max_length=60),
        max_length=100,
        required=False,
    )

    class Meta:
        model = FashionProfile

        fields = [
            "id",
            "preferred_collection",
            "preferred_clothing",
            "preferred_fit",
            "preferred_size",
            "height_cm",
            "chest_cm",
            "waist_cm",
            "hips_cm",
            "shoulder_cm",
            "favorite_colors",
            "favorite_fabrics",
            "preferred_occasions",
            "style_preferences",
            "minimum_budget",
            "maximum_budget",
            "seasonal_palette",
            "recommended_colors",
            "personalization_enabled",
            "color_profile_consent",
            "created_at",
            "updated_at",
        ]

        read_only_fields = [
            "id",
            "created_at",
            "updated_at",
        ]

    def validate(self, attrs):
        instance = self.instance

        def current(field, default=None):
            return attrs.get(
                field,
                getattr(instance, field, default)
            )

        minimum = current("minimum_budget")
        maximum = current("maximum_budget")

        if (
            minimum is not None
            and maximum is not None
            and minimum > maximum
        ):
            raise serializers.ValidationError({
                "maximum_budget":
                    "Maximum budget cannot be lower than minimum budget."
            })

        consent = current("color_profile_consent", False)

        if not consent:
            if (
                attrs.get("seasonal_palette")
                or attrs.get("recommended_colors")
            ):
                raise serializers.ValidationError({
                    "color_profile_consent":
                        "Consent is required to save color analysis."
                })

            attrs["seasonal_palette"] = ""
            attrs["recommended_colors"] = []

        for field in [
            "favorite_colors",
            "favorite_fabrics",
            "preferred_occasions",
            "style_preferences",
            "recommended_colors",
        ]:
            if field in attrs:
                attrs[field] = list(dict.fromkeys(
                    value.strip()
                    for value in attrs[field]
                    if value.strip()
                ))

        return attrs
