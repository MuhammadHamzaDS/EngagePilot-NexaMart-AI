
from django.core.exceptions import (
    ValidationError as DjangoValidationError,
)

from django.utils import timezone

from rest_framework import serializers

from .models import WardrobeItem


class WardrobeItemSerializer(
    serializers.ModelSerializer
):

    has_image = serializers.SerializerMethodField()

    image_endpoint = serializers.SerializerMethodField()

    available_for_outfit = serializers.BooleanField(
        read_only=True,
    )

    wear_count = serializers.IntegerField(
        read_only=True,
        default=0,
    )

    last_worn = serializers.DateField(
        read_only=True,
        allow_null=True,
        default=None,
    )

    occasions = serializers.ListField(
        child=serializers.CharField(
            max_length=60,
        ),
        max_length=20,
        required=False,
    )

    class Meta:

        model = WardrobeItem

        fields = [
            "id",
            "name",
            "category",
            "clothing_type",
            "brand",
            "fabric",
            "size",
            "fit",
            "color_name",
            "color_hex",
            "color_source",
            "detected_colors",
            "season",
            "occasions",
            "condition",
            "laundry_status",
            "purchase_price",
            "purchase_date",
            "notes",
            "is_favorite",
            "is_archived",
            "has_image",
            "image_endpoint",
            "available_for_outfit",
            "wear_count",
            "last_worn",
            "created_at",
            "updated_at",
        ]

        read_only_fields = [
            "id",
            "color_source",
            "detected_colors",
            "created_at",
            "updated_at",
        ]

    def get_has_image(self, obj):
        return bool(obj.image)

    def get_image_endpoint(self, obj):

        if not obj.image:
            return None

        return (
            f"/digital-wardrobe/items/"
            f"{obj.pk}/image/"
        )

    def validate_name(self, value):

        value = value.strip()

        if not value:
            raise serializers.ValidationError(
                "Clothing name is required."
            )

        return value

    def validate_purchase_date(self, value):

        if value and value > timezone.localdate():

            raise serializers.ValidationError(
                "Purchase date cannot be in the future."
            )

        return value

    def validate_color_hex(self, value):
        return value.strip().upper()

    def validate_occasions(self, values):

        return list(dict.fromkeys(
            value.strip().casefold()
            for value in values
            if value.strip()
        ))

    def validate(self, attrs):

        if (
            "color_name" in attrs
            or "color_hex" in attrs
        ):

            previous_name = getattr(
                self.instance,
                "color_name",
                "",
            )

            previous_hex = getattr(
                self.instance,
                "color_hex",
                "",
            )

            current_name = attrs.get(
                "color_name",
                previous_name,
            )

            current_hex = attrs.get(
                "color_hex",
                previous_hex,
            )

            if (
                current_name != previous_name
                or current_hex != previous_hex
            ):

                if (
                    "color_name" in attrs
                    and "color_hex" not in attrs
                ):
                    attrs["color_hex"] = ""

                if (
                    "color_hex" in attrs
                    and "color_name" not in attrs
                ):
                    attrs["color_name"] = ""

                if (
                    attrs.get("color_name")
                    or attrs.get("color_hex")
                ):

                    attrs["color_source"] = (
                        WardrobeItem.ColorSource.MANUAL
                    )

                else:

                    attrs["color_source"] = (
                        WardrobeItem.ColorSource.UNKNOWN
                    )

        return attrs

    def create(self, validated_data):

        try:

            return WardrobeItem.objects.create(
                **validated_data
            )

        except DjangoValidationError as exc:

            raise serializers.ValidationError(
                exc.message_dict
                if hasattr(exc, "message_dict")
                else exc.messages
            ) from exc

    def update(self, instance, validated_data):

        try:

            for field, value in validated_data.items():
                setattr(instance, field, value)

            if validated_data:

                instance.save(
                    update_fields=[
                        *validated_data.keys(),
                        "updated_at",
                    ]
                )

            return instance

        except DjangoValidationError as exc:

            raise serializers.ValidationError(
                exc.message_dict
                if hasattr(exc, "message_dict")
                else exc.messages
            ) from exc


class FavoriteSerializer(serializers.Serializer):

    is_favorite = serializers.BooleanField()


class ArchiveSerializer(serializers.Serializer):

    is_archived = serializers.BooleanField()


class LaundrySerializer(serializers.Serializer):

    laundry_status = serializers.ChoiceField(
        choices=WardrobeItem.LaundryStatus.choices
    )
