from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import (
    MinValueValidator,
    MaxValueValidator,
)
from django.db import models

from apps.products.models import Product
from apps.variants.models import ProductAttributeValue


def measurement(maximum=400):
    return models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(Decimal("1")),
            MaxValueValidator(Decimal(str(maximum))),
        ],
    )


class ProductSizeChart(models.Model):

    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="size_charts",
    )

    size = models.ForeignKey(
        ProductAttributeValue,
        on_delete=models.PROTECT,
        related_name="size_chart_entries",
        limit_choices_to={
            "attribute__slug": "size"
        },
    )

    height_min_cm = measurement(300)
    height_max_cm = measurement(300)

    chest_min_cm = measurement()
    chest_max_cm = measurement()

    waist_min_cm = measurement()
    waist_max_cm = measurement()

    hips_min_cm = measurement()
    hips_max_cm = measurement()

    shoulder_min_cm = measurement(150)
    shoulder_max_cm = measurement(150)

    source = models.CharField(
        max_length=200,
        help_text="Manufacturer, supplier or verified body-size chart.",
    )

    notes = models.TextField(
        blank=True,
    )

    is_verified = models.BooleanField(
        default=False,
    )

    is_active = models.BooleanField(
        default=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:

        ordering = [
            "product__name",
            "size__display_order",
        ]

        constraints = [
            models.UniqueConstraint(
                fields=["product", "size"],
                name="unique_product_size_chart",
            ),
        ]

        indexes = [
            models.Index(
                fields=[
                    "product",
                    "is_active",
                    "is_verified",
                ],
                name="size_chart_lookup_idx",
            ),
        ]

        verbose_name = "Product Size Chart"
        verbose_name_plural = "Product Size Charts"

    def clean(self):
        super().clean()

        errors = {}
        valid_ranges = 0

        if self.size_id:
            selected_size = (
                ProductAttributeValue.objects
                .filter(pk=self.size_id)
                .select_related("attribute")
                .first()
            )

            if (
                selected_size is None
                or selected_size.attribute.slug != "size"
            ):
                errors["size"] = (
                    "Select a valid size attribute."
                )

        for field in [
            "height",
            "chest",
            "waist",
            "hips",
            "shoulder",
        ]:
            minimum = getattr(
                self,
                f"{field}_min_cm"
            )

            maximum = getattr(
                self,
                f"{field}_max_cm"
            )

            if minimum is None and maximum is None:
                continue

            if minimum is None or maximum is None:
                errors[f"{field}_min_cm"] = (
                    "Both minimum and maximum are required."
                )
                continue

            if minimum > maximum:
                errors[f"{field}_max_cm"] = (
                    "Maximum cannot be lower than minimum."
                )
                continue

            valid_ranges += 1

        if valid_ranges == 0:
            errors["__all__"] = (
                "Provide at least one complete measurement range."
            )

        if not self.source.strip():
            errors["source"] = (
                "Specify the measurement chart source."
            )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.product.name} - {self.size.value}"
