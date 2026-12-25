
from decimal import Decimal

from django.db import transaction

from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from apps.products.models import Product
from apps.variants.models import ProductVariant

from .models import Cart, CartItem
from .permissions import IsCustomer
from .services import add_item_to_cart


class OutfitCartThrottle(UserRateThrottle):
    scope = "outfit_cart"
    rate = "15/minute"


class OutfitLineSerializer(serializers.Serializer):

    product_id = serializers.IntegerField(
        min_value=1,
        max_value=9223372036854775807,
    )

    variant_id = serializers.IntegerField(
        min_value=1,
        max_value=9223372036854775807,
        required=False,
        allow_null=True,
    )

    expected_price = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=Decimal("0"),
    )

    expected_quantity = serializers.IntegerField(
        min_value=0,
        max_value=2147483647,
    )


class OutfitCartSerializer(serializers.Serializer):

    items = OutfitLineSerializer(
        many=True,
        min_length=2,
        max_length=6,
    )

    def validate_items(self, items):

        ids = [
            item["product_id"]
            for item in items
        ]

        if len(ids) != len(set(ids)):
            raise serializers.ValidationError(
                "Duplicate outfit products are not allowed."
            )

        return items


class OutfitCartView(APIView):

    permission_classes = [
        IsAuthenticated,
        IsCustomer,
    ]

    throttle_classes = [OutfitCartThrottle]

    def post(self, request):

        serializer = OutfitCartSerializer(
            data=request.data
        )

        serializer.is_valid(
            raise_exception=True
        )

        entries = sorted(
            serializer.validated_data["items"],
            key=lambda line: line["product_id"],
        )

        try:

            with transaction.atomic():

                cart, _ = Cart.objects.get_or_create(
                    user=request.user
                )

                cart = (
                    Cart.objects
                    .select_for_update()
                    .get(pk=cart.pk)
                )

                added = []
                added_total = Decimal("0.00")

                for entry in entries:

                    product = (
                        Product.objects
                        .select_for_update()
                        .select_related("category")
                        .get(pk=entry["product_id"])
                    )

                    variant = None

                    if entry.get("variant_id") is not None:

                        variant = (
                            ProductVariant.objects
                            .select_for_update()
                            .select_related("product")
                            .get(
                                pk=entry["variant_id"],
                                product_id=product.pk,
                            )
                        )

                    elif product.variants.exists():

                        raise serializers.ValidationError({
                            "detail": (
                                f"Select a valid size for "
                                f"{product.name}."
                            )
                        })

                    current_price = (
                        variant.final_price
                        if variant is not None
                        else product.final_price
                    )

                    if current_price != entry["expected_price"]:

                        raise serializers.ValidationError({
                            "detail": (
                                f"The price of {product.name} "
                                "has changed. Generate a new look."
                            )
                        })

                    existing = (
                        CartItem.objects
                        .select_for_update()
                        .filter(
                            cart=cart,
                            product=product,
                            variant=variant,
                        )
                        .first()
                    )

                    current_quantity = (
                        existing.quantity
                        if existing else 0
                    )

                    if current_quantity != entry["expected_quantity"]:

                        raise serializers.ValidationError({
                            "detail": (
                                "Your cart has changed. "
                                "Refresh your cart before trying again."
                            )
                        })

                    item, created = add_item_to_cart(
                        customer=request.user,
                        product=product,
                        variant=variant,
                        quantity=1,
                    )

                    added_total += item.unit_price

                    added.append({
                        "cart_item_id": item.pk,
                        "product_id": product.pk,
                        "variant_id": (
                            variant.pk if variant else None
                        ),
                        "name": product.name,
                        "created": created,
                        "quantity": item.quantity,
                        "unit_price": str(item.unit_price),
                    })

                result = {
                    "success": True,
                    "message": (
                        "Your complete look was added to the cart."
                    ),
                    "added_items": added,
                    "added_count": len(added),
                    "added_total": str(added_total),
                    "cart_count": cart.total_items,
                }

        except (
            Product.DoesNotExist,
            ProductVariant.DoesNotExist,
        ):

            raise serializers.ValidationError({
                "detail": (
                    "A selected product or variant "
                    "is no longer available."
                )
            })

        response = Response(
            result,
            status=status.HTTP_200_OK,
        )

        response["Cache-Control"] = "private, no-store"

        return response
