
from unittest.mock import patch

from django.test import TestCase
from django.core.cache import cache

from rest_framework.test import APIClient

from apps.accounts.models import User

from .models import WardrobeItem

from .recommendations import (
    generate_wardrobe_outfits,
)

from .context_intelligence import (
    build_context,
    weather_category,
    weather_guidance,
    item_occasion_score,
    item_weather_score,
    score_context,
)


class WardrobeContextTests(TestCase):

    def setUp(self):

        cache.clear()

        self.user = User.objects.create_user(
            username="weather_wardrobe",
            email="weatherwardrobe@example.test",
            password="Test_Only_2026!",
            role=User.Role.CUSTOMER,
        )

        self.client = APIClient()

        self.client.force_authenticate(
            user=self.user
        )

        self.url = "/api/digital-wardrobe/recommend/"

        self.cotton = self.create(
            "Cotton Kurta",
            "top",
            "Cotton",
            "SUMMER",
            ["eid", "traditional"],
        )

        self.wool = self.create(
            "Wool Sweater",
            "top",
            "Wool",
            "WINTER",
            ["casual"],
        )

        self.bottom = self.create(
            "White Shalwar",
            "bottom",
            "Cotton",
            "ALL_SEASON",
            ["eid"],
        )

        self.shoes = self.create(
            "Brown Shoes",
            "footwear",
            "Leather",
            "ALL_SEASON",
            [],
        )

    def create(
        self,
        name,
        category,
        fabric,
        season,
        occasions,
    ):

        return WardrobeItem.objects.create(
            owner=self.user,
            name=name,
            category=category,
            fabric=fabric,
            season=season,
            occasions=occasions,
            clothing_type="EASTERN",
            color_name="Black",
            color_hex="#000000",
        )

    def test_very_hot(self):
        self.assertEqual(
            weather_category(40),
            "Very Hot",
        )

    def test_hot(self):
        self.assertEqual(
            weather_category(32),
            "Hot",
        )

    def test_cold(self):
        self.assertEqual(
            weather_category(10),
            "Cold",
        )

    def test_very_cold(self):
        self.assertEqual(
            weather_category(4),
            "Very Cold",
        )

    def test_unknown(self):
        self.assertEqual(
            weather_category(None),
            "Unknown",
        )

    def test_weather_guidance(self):
        self.assertIn(
            "cotton",
            weather_guidance(40).lower(),
        )

    def test_manual_weather(self):

        context = build_context(
            temperature=35
        )

        self.assertEqual(
            context["temperature"],
            35,
        )

    def test_manual_priority(self):

        context = build_context(
            city="Sahiwal",
            temperature=28,
        )

        self.assertEqual(
            context["weather"]["mode"],
            "manual",
        )

    def test_live_weather(self):

        with patch(
            "apps.outfit_recommender.intelligence.get_live_weather",
            return_value={
                "temperature": 12,
                "city": "Sahiwal",
            },
        ):

            context = build_context(
                city="Sahiwal"
            )

        self.assertEqual(
            context["weather"]["mode"],
            "live",
        )

    def test_weather_failure(self):

        with patch(
            "apps.outfit_recommender.intelligence.get_live_weather",
            side_effect=RuntimeError("offline"),
        ):

            context = build_context(
                city="Sahiwal"
            )

        self.assertIsNone(
            context["temperature"]
        )

    def test_invalid_occasion(self):

        with self.assertRaises(ValueError):

            build_context(
                occasion="invalid"
            )

    def test_personal_occasion_tag(self):

        score = item_occasion_score(
            {"occasions": ["eid"]},
            "eid",
        )

        self.assertEqual(score, 100)

    def test_cotton_summer(self):

        score = item_weather_score(
            {
                "category": "top",
                "fabric": "Cotton",
                "season": "SUMMER",
            },
            40,
        )

        self.assertEqual(score, 95)

    def test_wool_winter(self):

        score = item_weather_score(
            {
                "category": "top",
                "fabric": "Wool",
                "season": "WINTER",
            },
            10,
        )

        self.assertEqual(score, 95)

    def test_wool_hot_weather(self):

        score = item_weather_score(
            {
                "category": "top",
                "fabric": "Wool",
                "season": "WINTER",
            },
            40,
        )

        self.assertLess(score, 30)

    def test_no_weather(self):

        score = item_weather_score(
            {"category": "top"},
            None,
        )

        self.assertIsNone(score)

    def test_footwear_weather(self):

        score = item_weather_score(
            {"category": "footwear"},
            35,
        )

        self.assertIsNone(score)

    def test_high_temperature_ranking(self):

        result = generate_wardrobe_outfits(
            user=self.user,
            temperature=40,
        )

        ids = [
            item["id"]
            for item in result["best_look"]["items"]
        ]

        self.assertIn(self.cotton.pk, ids)
        self.assertNotIn(self.wool.pk, ids)

    def test_low_temperature_ranking(self):

        result = generate_wardrobe_outfits(
            user=self.user,
            temperature=8,
        )

        ids = [
            item["id"]
            for item in result["best_look"]["items"]
        ]

        self.assertIn(self.wool.pk, ids)

    def test_eid_ranking(self):

        result = generate_wardrobe_outfits(
            user=self.user,
            occasion="eid",
        )

        ids = [
            item["id"]
            for item in result["best_look"]["items"]
        ]

        self.assertIn(self.cotton.pk, ids)

    def test_score_preserved_without_context(self):

        result = score_context(
            [],
            {"score": 85, "reasons": []},
            {
                "temperature": None,
                "occasion": None,
            },
        )

        self.assertEqual(result["score"], 85)

    def test_api_weather(self):

        response = self.client.post(
            self.url,
            {
                "temperature": 38,
                "occasion": "eid",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            200,
            response.data,
        )

        self.assertEqual(
            response.data["weather_category"],
            "Very Hot",
        )

    def test_api_invalid_city(self):

        response = self.client.post(
            self.url,
            {"city": "InvalidCity"},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            400,
        )

    def test_api_invalid_temperature(self):

        response = self.client.post(
            self.url,
            {"temperature": 95},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            400,
        )

    def test_api_invalid_occasion(self):

        response = self.client.post(
            self.url,
            {"occasion": "unsupported"},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            400,
        )
