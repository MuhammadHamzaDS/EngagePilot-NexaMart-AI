
from datetime import timedelta

from django.test import TestCase
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.conf import settings

from pathlib import Path

from apps.accounts.models import User

from .models import (
    WardrobeItem,
    SavedOutfit,
    SavedOutfitItem,
    OutfitPlan,
    WearHistory,
)

from .storage import (
    private_storage,
    wardrobe_image_path,
)


class WardrobeModelTests(TestCase):

    def setUp(self):

        self.user = User.objects.create_user(
            username="wardrobe_customer",
            email="wardrobe@example.test",
            password="Test_Only_2026!",
            role=User.Role.CUSTOMER,
        )

        self.other = User.objects.create_user(
            username="wardrobe_other",
            email="wardrobe_other@example.test",
            password="Test_Only_2026!",
            role=User.Role.CUSTOMER,
        )

        self.item = WardrobeItem.objects.create(
            owner=self.user,
            name="Black Kurta",
            category="top",
            color_name="Black",
            color_hex="#000000",
            fabric="Cotton",
        )

        self.outfit = SavedOutfit.objects.create(
            owner=self.user,
            name="Friday Collection",
        )

    def test_create_item(self):
        self.assertEqual(
            self.item.name,
            "Black Kurta",
        )

    def test_default_clean(self):
        self.assertTrue(
            self.item.available_for_outfit
        )

    def test_laundry_exclusion(self):
        self.item.laundry_status = "WASHING"
        self.assertFalse(
            self.item.available_for_outfit
        )

    def test_archived_exclusion(self):
        self.item.is_archived = True
        self.assertFalse(
            self.item.available_for_outfit
        )

    def test_invalid_hex(self):
        self.item.color_hex = "INVALID"

        with self.assertRaises(ValidationError):
            self.item.save()

    def test_invalid_category(self):
        self.item.category = "invalid"

        with self.assertRaises(ValidationError):
            self.item.save()

    def test_negative_price(self):
        self.item.purchase_price = -1

        with self.assertRaises(ValidationError):
            self.item.save()

    def test_blank_name(self):
        self.item.name = "   "

        with self.assertRaises(ValidationError):
            self.item.save()

    def test_future_purchase(self):

        self.item.purchase_date = (
            timezone.localdate()
            + timedelta(days=1)
        )

        with self.assertRaises(ValidationError):
            self.item.save()

    def test_invalid_occasions(self):
        self.item.occasions = "wedding"

        with self.assertRaises(ValidationError):
            self.item.save()

    def test_create_outfit(self):

        SavedOutfitItem.objects.create(
            outfit=self.outfit,
            item=self.item,
        )

        self.assertEqual(
            self.outfit.items.count(),
            1,
        )

    def test_duplicate_outfit_item(self):

        SavedOutfitItem.objects.create(
            outfit=self.outfit,
            item=self.item,
        )

        with self.assertRaises(ValidationError):

            SavedOutfitItem.objects.create(
                outfit=self.outfit,
                item=self.item,
            )

    def test_cross_customer_item(self):

        other_item = WardrobeItem.objects.create(
            owner=self.other,
            name="Other Shirt",
            category="top",
        )

        with self.assertRaises(ValidationError):

            SavedOutfitItem.objects.create(
                outfit=self.outfit,
                item=other_item,
            )

    def test_create_plan(self):

        plan = OutfitPlan.objects.create(
            owner=self.user,
            outfit=self.outfit,
            date=timezone.localdate(),
        )

        self.assertEqual(
            plan.owner_id,
            self.user.pk,
        )

    def test_cross_customer_plan(self):

        with self.assertRaises(ValidationError):

            OutfitPlan.objects.create(
                owner=self.other,
                outfit=self.outfit,
                date=timezone.localdate(),
            )

    def test_wear_history(self):

        WearHistory.objects.create(
            owner=self.user,
            item=self.item,
        )

        self.assertEqual(
            self.item.wear_history.count(),
            1,
        )

    def test_duplicate_wear_history(self):

        WearHistory.objects.create(
            owner=self.user,
            item=self.item,
        )

        with self.assertRaises(ValidationError):

            WearHistory.objects.create(
                owner=self.user,
                item=self.item,
            )

    def test_future_wear_history(self):

        with self.assertRaises(ValidationError):

            WearHistory.objects.create(
                owner=self.user,
                item=self.item,
                worn_on=(
                    timezone.localdate()
                    + timedelta(days=1)
                ),
            )

    def test_cross_customer_history(self):

        with self.assertRaises(ValidationError):

            WearHistory.objects.create(
                owner=self.other,
                item=self.item,
            )

    def test_private_storage_location(self):

        root = Path(
            private_storage.location
        ).resolve()

        media = Path(
            settings.MEDIA_ROOT
        ).resolve()

        self.assertNotEqual(root, media)
        self.assertNotIn(media, root.parents)

    def test_public_image_url_blocked(self):

        with self.assertRaises(ValueError):
            private_storage.url("private.webp")

    def test_unique_image_names(self):

        first = wardrobe_image_path(
            self.item,
            "photo.jpg",
        )

        second = wardrobe_image_path(
            self.item,
            "photo.jpg",
        )

        self.assertNotEqual(first, second)

    def test_image_owner_folder(self):

        path = wardrobe_image_path(
            self.item,
            "photo.jpg",
        )

        self.assertTrue(
            path.startswith(
                f"customers/{self.user.pk}/"
            )
        )

    def test_image_extension(self):

        path = wardrobe_image_path(
            self.item,
            "photo.png",
        )

        self.assertTrue(
            path.endswith(".webp")
        )
