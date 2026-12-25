
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import (
    MinValueValidator,
    RegexValidator,
)
from django.db import models
from django.db.models import Q
from django.utils import timezone

from .storage import (
    private_storage,
    wardrobe_image_path,
)


class WardrobeItem(models.Model):

    class Category(models.TextChoices):

        TOP = "top", "Top"
        BOTTOM = "bottom", "Bottom"
        FULL_OUTFIT = "full_outfit", "Full Outfit"
        FOOTWEAR = "footwear", "Footwear"
        OUTERWEAR = "outerwear", "Outerwear"
        ACCESSORY = "accessory", "Accessory"
        BAG = "bag", "Bag"
        SCARF = "scarf", "Scarf"
        OTHER = "other", "Other"


    class Season(models.TextChoices):

        SUMMER = "SUMMER", "Summer"
        WINTER = "WINTER", "Winter"
        ALL_SEASON = "ALL_SEASON", "All Season"


    class ClothingType(models.TextChoices):

        EASTERN = "EASTERN", "Eastern"
        WESTERN = "WESTERN", "Western"
        OTHER = "OTHER", "Other"


    class Condition(models.TextChoices):

        NEW = "NEW", "New"
        EXCELLENT = "EXCELLENT", "Excellent"
        GOOD = "GOOD", "Good"
        WORN = "WORN", "Worn"


    class LaundryStatus(models.TextChoices):

        CLEAN = "CLEAN", "Clean"
        WORN = "WORN", "Worn"
        WASHING = "WASHING", "Washing"
        DRYING = "DRYING", "Drying"


    class ColorSource(models.TextChoices):

        MANUAL = "MANUAL", "Manual"
        AUTOMATIC = "AUTOMATIC", "Automatic"
        UNKNOWN = "UNKNOWN", "Unknown"


    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="wardrobe_items",
    )

    name = models.CharField(max_length=150)

    category = models.CharField(
        max_length=30,
        choices=Category.choices,
    )

    clothing_type = models.CharField(
        max_length=20,
        choices=ClothingType.choices,
        default=ClothingType.OTHER,
    )

    brand = models.CharField(
        max_length=100,
        blank=True,
    )

    fabric = models.CharField(
        max_length=100,
        blank=True,
    )

    size = models.CharField(
        max_length=30,
        blank=True,
    )

    fit = models.CharField(
        max_length=30,
        blank=True,
    )

    color_name = models.CharField(
        max_length=80,
        blank=True,
    )

    color_hex = models.CharField(
        max_length=7,
        blank=True,
        validators=[
            RegexValidator(
                regex=r"^#[0-9A-Fa-f]{6}$",
                message="Use a valid six-digit HEX color.",
            )
        ],
    )

    color_source = models.CharField(
        max_length=20,
        choices=ColorSource.choices,
        default=ColorSource.UNKNOWN,
    )

    detected_colors = models.JSONField(
        default=list,
        blank=True,
    )

    image = models.ImageField(
        storage=private_storage,
        upload_to=wardrobe_image_path,
        max_length=255,
        blank=True,
    )

    season = models.CharField(
        max_length=20,
        choices=Season.choices,
        default=Season.ALL_SEASON,
    )

    occasions = models.JSONField(
        default=list,
        blank=True,
    )

    condition = models.CharField(
        max_length=20,
        choices=Condition.choices,
        default=Condition.GOOD,
    )

    laundry_status = models.CharField(
        max_length=20,
        choices=LaundryStatus.choices,
        default=LaundryStatus.CLEAN,
    )

    purchase_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(Decimal("0.00"))
        ],
    )

    purchase_date = models.DateField(
        null=True,
        blank=True,
    )

    notes = models.TextField(
        max_length=1000,
        blank=True,
    )

    is_favorite = models.BooleanField(
        default=False,
    )

    is_archived = models.BooleanField(
        default=False,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:

        ordering = ["-created_at"]

        indexes = [
            models.Index(
                fields=["owner", "category", "is_archived"]
            ),
            models.Index(
                fields=["owner", "is_favorite"]
            ),
            models.Index(
                fields=["owner", "laundry_status"]
            ),
            models.Index(
                fields=["owner", "season"]
            ),
        ]

        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(purchase_price__isnull=True)
                    | Q(purchase_price__gte=0)
                ),
                name="wardrobe_nonnegative_price",
            )
        ]

    def clean(self):

        super().clean()

        errors = {}

        if not str(self.name or "").strip():

            errors["name"] = (
                "Item name is required."
            )

        if (
            self.purchase_date
            and self.purchase_date > timezone.localdate()
        ):
            errors["purchase_date"] = (
                "Purchase date cannot be in the future."
            )

        if not isinstance(self.occasions, list):

            errors["occasions"] = (
                "Occasions must be a list."
            )

        elif (
            len(self.occasions) > 20
            or any(
                not isinstance(value, str)
                or not value.strip()
                or len(value) > 60
                for value in self.occasions
            )
        ):
            errors["occasions"] = (
                "Invalid occasion values."
            )

        if (
            not isinstance(self.detected_colors, list)
            or len(self.detected_colors) > 10
        ):
            errors["detected_colors"] = (
                "Invalid detected color list."
            )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):

        self.name = self.name.strip()
        self.color_hex = self.color_hex.upper()

        self.full_clean()

        super().save(*args, **kwargs)

    @property
    def available_for_outfit(self):

        return (
            not self.is_archived
            and self.laundry_status
            == self.LaundryStatus.CLEAN
        )

    def __str__(self):
        return self.name


class SavedOutfit(models.Model):

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="saved_wardrobe_outfits",
    )

    name = models.CharField(
        max_length=150,
    )

    items = models.ManyToManyField(
        WardrobeItem,
        through="SavedOutfitItem",
        related_name="saved_outfits",
    )

    occasion = models.CharField(
        max_length=60,
        blank=True,
    )

    notes = models.TextField(
        max_length=1000,
        blank=True,
    )

    is_favorite = models.BooleanField(
        default=False,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:

        ordering = ["-created_at"]

        indexes = [
            models.Index(
                fields=["owner", "is_favorite"]
            ),
        ]

    def save(self, *args, **kwargs):

        self.name = self.name.strip()

        self.full_clean()

        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class SavedOutfitItem(models.Model):

    outfit = models.ForeignKey(
        SavedOutfit,
        on_delete=models.CASCADE,
        related_name="outfit_items",
    )

    item = models.ForeignKey(
        WardrobeItem,
        on_delete=models.CASCADE,
        related_name="outfit_entries",
    )

    display_order = models.PositiveIntegerField(
        default=0,
    )

    class Meta:

        ordering = ["display_order", "id"]

        constraints = [
            models.UniqueConstraint(
                fields=["outfit", "item"],
                name="unique_saved_outfit_item",
            ),
        ]

    def clean(self):

        super().clean()

        if self.outfit_id and self.item_id:

            if self.outfit.owner_id != self.item.owner_id:

                raise ValidationError(
                    "Wardrobe item and outfit must have the same owner."
                )

    def save(self, *args, **kwargs):

        self.full_clean()

        super().save(*args, **kwargs)


class OutfitPlan(models.Model):

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="wardrobe_plans",
    )

    outfit = models.ForeignKey(
        SavedOutfit,
        on_delete=models.CASCADE,
        related_name="plans",
    )

    date = models.DateField()

    occasion = models.CharField(
        max_length=60,
        blank=True,
    )

    notes = models.TextField(
        max_length=500,
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:

        ordering = ["date"]

        indexes = [
            models.Index(
                fields=["owner", "date"]
            ),
        ]

        constraints = [
            models.UniqueConstraint(
                fields=["owner", "outfit", "date"],
                name="unique_wardrobe_plan_day",
            ),
        ]

    def clean(self):

        super().clean()

        if self.outfit_id and self.owner_id:

            if self.outfit.owner_id != self.owner_id:

                raise ValidationError(
                    "You cannot plan another customer's outfit."
                )

    def save(self, *args, **kwargs):

        self.full_clean()

        super().save(*args, **kwargs)


class WearHistory(models.Model):

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="wardrobe_wear_history",
    )

    item = models.ForeignKey(
        WardrobeItem,
        on_delete=models.CASCADE,
        related_name="wear_history",
    )

    outfit = models.ForeignKey(
        SavedOutfit,
        on_delete=models.SET_NULL,
        related_name="wear_history",
        null=True,
        blank=True,
    )

    worn_on = models.DateField(
        default=timezone.localdate,
    )

    occasion = models.CharField(
        max_length=60,
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:

        ordering = ["-worn_on", "-created_at"]

        indexes = [
            models.Index(
                fields=["owner", "worn_on"]
            ),
            models.Index(
                fields=["item", "worn_on"]
            ),
        ]

        constraints = [
            models.UniqueConstraint(
                fields=["owner", "item", "worn_on"],
                name="unique_wardrobe_item_wear_day",
            ),
        ]

    def clean(self):

        super().clean()

        if (
            self.worn_on
            and self.worn_on > timezone.localdate()
        ):
            raise ValidationError({
                "worn_on": "Wear date cannot be in the future."
            })

        if (
            self.item_id
            and self.owner_id
            and self.item.owner_id != self.owner_id
        ):
            raise ValidationError(
                "Invalid wardrobe item owner."
            )

        if self.outfit_id:

            if self.outfit.owner_id != self.owner_id:
                raise ValidationError(
                    "Invalid outfit owner."
                )

            if not self.outfit.items.filter(
                pk=self.item_id
            ).exists():

                raise ValidationError(
                    "This item does not belong to the outfit."
                )

    def save(self, *args, **kwargs):

        self.full_clean()

        super().save(*args, **kwargs)
