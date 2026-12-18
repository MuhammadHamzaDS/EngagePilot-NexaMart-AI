from rest_framework import serializers

from .models import Category, Product, ProductImage


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category

        fields = [
            "id",
            "name",
            "slug",
            "description",
            "image",
            "is_active",
            "created_at",
            "updated_at",
        ]

        read_only_fields = [
            "id",
            "slug",
            "created_at",
            "updated_at",
        ]


class ProductImageSerializer(serializers.ModelSerializer):
    product_id = serializers.PrimaryKeyRelatedField(
        queryset=Product.objects.all(),
        source="product",
        write_only=True,
    )

    class Meta:
        model = ProductImage

        fields = [
            "id",
            "product_id",
            "image",
            "alt_text",
            "is_primary",
            "created_at",
        ]

        read_only_fields = [
            "id",
            "created_at",
        ]


class ProductSerializer(serializers.ModelSerializer):
    category = CategorySerializer(
        read_only=True,
    )

    category_id = serializers.PrimaryKeyRelatedField(
        queryset=Category.objects.filter(
            is_active=True,
        ),
        source="category",
        write_only=True,
    )

    images = ProductImageSerializer(
        many=True,
        read_only=True,
    )

    final_price = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        read_only=True,
    )

    average_rating = serializers.FloatField(
        read_only=True,
        allow_null=True,
    )

    review_count = serializers.IntegerField(
        read_only=True,
    )

    in_stock = serializers.SerializerMethodField()
    available_stock = serializers.SerializerMethodField()
    has_variants = serializers.SerializerMethodField()

    def get_has_variants(self, obj):
        from apps.variants.models import ProductVariant
        return ProductVariant.objects.filter(product=obj).exists()

    def get_available_stock(self, obj):
        from django.db.models import Sum
        from apps.variants.models import ProductVariant

        variants = ProductVariant.objects.filter(product=obj)

        if variants.exists():
            return variants.filter(
                is_active=True
            ).aggregate(total=Sum("stock"))["total"] or 0

        return obj.stock

    def get_in_stock(self, obj):
        return self.get_available_stock(obj) > 0


    class Meta:
        model = Product

        fields = [
            "id",
            "category",
            "category_id",
            "name",
            "slug",
            "sku",
            "description",
            "price",
            "discount_price",
            "final_price",
            "gender",
            "clothing_type",
            "fabric",
            "fit",
            "season",
            "care_instructions",
            "size_guide",
            "stock",
            "in_stock",
            "available_stock",
            "has_variants",
            "is_active",
            "is_featured",
            "average_rating",
            "review_count",
            "images",
            "created_at",
            "updated_at",
        ]

        read_only_fields = [
            "id",
            "slug",
            "final_price",
            "in_stock",
            "average_rating",
            "review_count",
            "created_at",
            "updated_at",
        ]

    def validate(self, attributes):
        price = attributes.get(
            "price",
            getattr(
                self.instance,
                "price",
                None,
            ),
        )

        discount_price = attributes.get(
            "discount_price",
            getattr(
                self.instance,
                "discount_price",
                None,
            ),
        )

        if (
            discount_price is not None
            and price is not None
            and discount_price >= price
        ):
            raise serializers.ValidationError(
                {
                    "discount_price": (
                        "Discount price must be lower "
                        "than the regular price."
                    )
                }
            )

        return attributes