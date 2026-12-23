
from django.conf import settings
from django.db import models
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.core.validators import MaxValueValidator


class FashionProfile(models.Model):

    class Fit(models.TextChoices):
        REGULAR = "REGULAR", "Regular"
        SLIM = "SLIM", "Slim"
        RELAXED = "RELAXED", "Relaxed"
        OVERSIZED = "OVERSIZED", "Oversized"

    class ClothingType(models.TextChoices):
        EASTERN = "EASTERN", "Eastern"
        WESTERN = "WESTERN", "Western"
        BOTH = "BOTH", "Both"
        OTHER = "OTHER", "Other"

    class Size(models.TextChoices):
        XS = "XS", "XS"
        S = "S", "S"
        M = "M", "M"
        L = "L", "L"
        XL = "XL", "XL"
        XXL = "XXL", "XXL"
        XXXL = "XXXL", "XXXL"

    class Collection(models.TextChoices):
        MEN = "MEN", "Men"
        WOMEN = "WOMEN", "Women"
        KIDS = "KIDS", "Kids"
        UNISEX = "UNISEX", "Unisex"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="fashion_profile",
    )

    preferred_collection = models.CharField(
        max_length=20,
        choices=Collection.choices,
        blank=True,
    )

    preferred_clothing = models.CharField(
        max_length=20,
        choices=ClothingType.choices,
        blank=True,
    )

    preferred_fit = models.CharField(
        max_length=20,
        choices=Fit.choices,
        blank=True,
    )

    preferred_size = models.CharField(
        max_length=10,
        choices=Size.choices,
        blank=True,
    )

    height_cm = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(1),
            MaxValueValidator(300),
        ],
    )

    chest_cm = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(1),
            MaxValueValidator(400),
        ],
    )

    waist_cm = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(1),
            MaxValueValidator(400),
        ],
    )

    hips_cm = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(1),
            MaxValueValidator(400),
        ],
    )

    shoulder_cm = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(1),
            MaxValueValidator(150),
        ],
    )

    favorite_colors = models.JSONField(
        default=list,
        blank=True,
    )

    favorite_fabrics = models.JSONField(
        default=list,
        blank=True,
    )

    preferred_occasions = models.JSONField(
        default=list,
        blank=True,
    )

    style_preferences = models.JSONField(
        default=list,
        blank=True,
    )

    minimum_budget = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0)],
    )

    maximum_budget = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0)],
    )

    seasonal_palette = models.CharField(
        max_length=80,
        blank=True,
    )

    recommended_colors = models.JSONField(
        default=list,
        blank=True,
    )

    personalization_enabled = models.BooleanField(
        default=False,
    )

    color_profile_consent = models.BooleanField(
        default=False,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        ordering = ["-updated_at"]
        verbose_name = "Fashion Profile"
        verbose_name_plural = "Fashion Profiles"

        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(minimum_budget__isnull=True)
                    | models.Q(maximum_budget__isnull=True)
                    | models.Q(
                        minimum_budget__lte=models.F("maximum_budget")
                    )
                ),
                name="fashion_valid_budget_range",
            ),
        ]

    def clean(self):
        super().clean()

        errors = {}

        if (
            self.minimum_budget is not None
            and self.maximum_budget is not None
            and self.minimum_budget > self.maximum_budget
        ):
            errors["maximum_budget"] = (
                "Maximum budget must be greater than or equal to minimum budget."
            )

        for field in (
            "favorite_colors",
            "favorite_fabrics",
            "preferred_occasions",
            "style_preferences",
            "recommended_colors",
        ):
            value = getattr(self, field)

            if not isinstance(value, list):
                errors[field] = "A list is required."

        if not self.color_profile_consent:
            if self.seasonal_palette or self.recommended_colors:
                errors["color_profile_consent"] = (
                    "Consent is required to save color analysis results."
                )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Fashion Profile #{self.user_id}"
