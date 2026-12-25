
from datetime import timedelta

from django.test import TestCase
from django.utils import timezone
from django.core.cache import cache

from rest_framework.test import APIClient

from apps.accounts.models import User

from .models import WardrobeItem, WearHistory

from .recommendations import (
    generate_wardrobe_outfits,
    freshness_score,
    pair_score,
)


class PersonalOutfitTests(TestCase):

    def setUp(self):

        cache.clear()

        self.user = User.objects.create_user(
            username="personal_stylist",
            email="stylist@example.test",
            password="Test_Only_2026!",
            role=User.Role.CUSTOMER,
        )

        self.other = User.objects.create_user(
            username="other_stylist",
            email="otherstylist@example.test",
            password="Test_Only_2026!",
            role=User.Role.CUSTOMER,
        )

        self.client = APIClient()

        self.client.force_authenticate(
            user=self.user
        )

        self.url = (
            "/api/digital-wardrobe/recommend/"
        )

        self.top = self.create(
            "Black Kurta",
            "top",
            "Black",
            "#000000",
        )

        self.bottom = self.create(
            "White Shalwar",
            "bottom",
            "White",
            "#FFFFFF",
        )

        self.shoes = self.create(
            "Brown Shoes",
            "footwear",
            "Brown",
            "#795548",
        )

    def create(
        self,
        name,
        category,
        color="",
        code="",
    ):

        return WardrobeItem.objects.create(
            owner=self.user,
            name=name,
            category=category,
            color_name=color,
            color_hex=code,
            clothing_type="EASTERN",
        )

    def generate(self, **kwargs):

        return generate_wardrobe_outfits(
            user=self.user,
            **kwargs,
        )

    def test_complete_outfit(self):

        result = self.generate()

        self.assertEqual(result["total_looks"], 1)

        self.assertEqual(
            len(result["best_look"]["items"]),
            3,
        )

    def test_selected_item(self):

        result = self.generate(
            item_id=self.top.pk
        )

        self.assertEqual(
            result["selected_item"]["id"],
            self.top.pk,
        )

    def test_favorite_ranking(self):

        alternative = self.create(
            "Favorite White Shalwar",
            "bottom",
            "White",
            "#FFFFFF",
        )

        alternative.is_favorite = True
        alternative.save()

        result = self.generate()

        ids = [
            item["id"]
            for item in result["best_look"]["items"]
        ]

        self.assertIn(alternative.pk, ids)

    def test_recent_wear_penalty(self):

        alternative = self.create(
            "Another Shalwar",
            "bottom",
            "White",
            "#FFFFFF",
        )

        WearHistory.objects.create(
            owner=self.user,
            item=self.bottom,
        )

        result = self.generate()

        ids = [
            item["id"]
            for item in result["best_look"]["items"]
        ]

        self.assertIn(alternative.pk, ids)

    def test_washing_exclusion(self):

        self.bottom.laundry_status = "WASHING"
        self.bottom.save()

        result = self.generate()

        self.assertEqual(
            result["total_looks"],
            0,
        )

    def test_drying_exclusion(self):

        self.top.laundry_status = "DRYING"
        self.top.save()

        self.assertEqual(
            self.generate()["total_looks"],
            0,
        )

    def test_archived_exclusion(self):

        self.shoes.is_archived = True
        self.shoes.save()

        result = self.generate()

        self.assertEqual(
            result["total_looks"],
            0,
        )

        self.assertIn(
            "footwear",
            result["missing_items"],
        )

    def test_full_outfit(self):

        dress = self.create(
            "Festive Suit",
            "full_outfit",
            "Maroon",
            "#800000",
        )

        result = self.generate(
            item_id=dress.pk
        )

        self.assertEqual(
            len(result["best_look"]["items"]),
            2,
        )

    def test_missing_bottom(self):

        self.bottom.delete()

        result = self.generate(
            item_id=self.top.pk
        )

        self.assertIn(
            "bottom",
            result["missing_items"],
        )

    def test_alternatives(self):

        self.create(
            "Beige Trousers",
            "bottom",
            "Beige",
            "#D8C3A5",
        )

        result = self.generate()

        self.assertEqual(
            result["total_looks"],
            2,
        )

    def test_maximum_results(self):

        for index in range(8):

            self.create(
                f"Shalwar {index}",
                "bottom",
                "White",
                "#FFFFFF",
            )

        self.assertEqual(
            self.generate(limit=5)["total_looks"],
            5,
        )

    def test_accessory(self):

        self.create(
            "Silver Watch",
            "accessory",
            "Silver",
            "#C0C0C0",
        )

        result = self.generate()

        self.assertTrue(
            result["best_look"]["optional_items"]
        )

    def test_accessories_disabled(self):

        self.create(
            "Silver Watch",
            "accessory",
        )

        result = self.generate(
            include_accessories=False
        )

        self.assertEqual(
            result["best_look"]["optional_items"],
            [],
        )

    def test_selected_accessory(self):

        watch = self.create(
            "Silver Watch",
            "accessory",
        )

        result = self.generate(
            item_id=watch.pk
        )

        ids = [
            item["id"]
            for item in result["best_look"]["items"]
        ]

        self.assertIn(watch.pk, ids)

    def test_foreign_item_excluded(self):

        foreign = WardrobeItem.objects.create(
            owner=self.other,
            name="Private Shirt",
            category="top",
        )

        with self.assertRaises(ValueError):

            self.generate(item_id=foreign.pk)

    def test_customer_isolation(self):

        result = generate_wardrobe_outfits(
            user=self.other
        )

        self.assertEqual(result["available_items"], 0)
        self.assertEqual(result["total_looks"], 0)

    def test_unknown_item(self):

        with self.assertRaises(ValueError):
            self.generate(item_id=999999)

    def test_today_freshness(self):

        self.assertEqual(
            freshness_score({
                "days_since_worn": 0
            }),
            10,
        )

    def test_never_worn(self):

        self.assertEqual(
            freshness_score({
                "days_since_worn": None
            }),
            100,
        )

    def test_old_history(self):

        WearHistory.objects.create(
            owner=self.user,
            item=self.top,
            worn_on=(
                timezone.localdate()
                - timedelta(days=20)
            ),
        )

        result = self.generate()

        self.assertEqual(
            result["best_look"]["freshness_score"],
            100,
        )

    def test_color_pair(self):

        result = pair_score(
            {"color_name": "Black"},
            {"color_name": "White"},
        )

        self.assertEqual(result["score"], 98)

    def test_missing_color(self):

        result = pair_score({}, {})

        self.assertFalse(
            result["color_assessed"]
        )

    def test_score_range(self):

        result = self.generate()

        score = result["best_look"]["score"]

        self.assertGreaterEqual(score, 0)
        self.assertLessEqual(score, 100)

    def test_no_duplicate_items(self):

        result = self.generate()

        ids = [
            item["id"]
            for item in result["best_look"]["items"]
        ]

        self.assertEqual(
            len(ids),
            len(set(ids)),
        )

    def test_api(self):

        response = self.client.post(
            self.url,
            {},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            200,
            response.data,
        )

    def test_guest_rejected(self):

        self.client.force_authenticate(user=None)

        response = self.client.post(
            self.url,
            {},
            format="json",
        )

        self.assertIn(
            response.status_code,
            [401, 403],
        )

    def test_invalid_limit(self):

        response = self.client.post(
            self.url,
            {"limit": 25},
            format="json",
        )

        self.assertEqual(response.status_code, 400)

    def test_admin_rejected(self):

        self.user.role = User.Role.ADMIN
        self.user.save()

        response = self.client.post(
            self.url,
            {},
            format="json",
        )

        self.assertEqual(response.status_code, 403)

    def test_private_cache(self):

        response = self.client.post(
            self.url,
            {},
            format="json",
        )

        self.assertIn(
            "no-store",
            response["Cache-Control"],
        )

    def test_no_public_image_url(self):

        result = self.generate()

        for item in result["best_look"]["items"]:

            self.assertNotIn(
                "image_url",
                item,
            )
