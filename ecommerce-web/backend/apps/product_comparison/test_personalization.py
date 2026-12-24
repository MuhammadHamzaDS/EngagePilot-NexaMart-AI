from unittest.mock import patch

from django.test import TestCase
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser

from apps.products.models import Product, Category
from apps.fashion_profile.models import FashionProfile

from apps.fabric_intelligence.weather import WeatherUnavailable

from .personalization import (
    personalized_comparison,
    get_comparison_preferences,
    resolve_comparison_weather,
    select_customer_variant,
)


class PersonalComparisonTests(TestCase):

    def setUp(self):

        self.user = get_user_model().objects.create_user(
            username="compare_customer",
            email="compare@example.com",
            role="CUSTOMER",
        )

        category = Category.objects.create(
            name="Personal Comparison Clothing"
        )

        self.products = []

        for index, fabric in enumerate(["Cotton", "Velvet"]):

            item = Product.objects.create(
                category=category,
                name=f"Test Product {index}",
                sku=f"PC-{index}",
                fabric=fabric,
                gender="MEN",
                clothing_type="EASTERN",
                fit="REGULAR",
                price=3500 + index * 2000,
                stock=10,
                description="Test product",
            )

            self.products.append(item.pk)

    def compare(self, **kwargs):

        return personalized_comparison(
            user=self.user,
            product_ids=self.products,
            **kwargs,
        )

    def test_guest_rejected(self):

        with self.assertRaises(ValueError):

            get_comparison_preferences(
                AnonymousUser(),
                True,
            )

    def test_no_profile(self):

        result = self.compare(use_profile=True)

        self.assertFalse(result["profile_used"])

    def test_disabled_profile(self):

        FashionProfile.objects.create(
            user=self.user,
            favorite_fabrics=["Velvet"],
            personalization_enabled=False,
        )

        result = self.compare(use_profile=True)

        self.assertFalse(result["profile_used"])

    def test_profile_enabled(self):

        FashionProfile.objects.create(
            user=self.user,
            favorite_fabrics=["Velvet"],
            personalization_enabled=True,
        )

        result = self.compare(use_profile=True)

        self.assertTrue(result["profile_used"])

        self.assertEqual(
            result["highlights"]["best_match_id"],
            self.products[1],
        )

    def test_explicit_opt_out(self):

        FashionProfile.objects.create(
            user=self.user,
            favorite_fabrics=["Cotton"],
            personalization_enabled=True,
        )

        result = self.compare(use_profile=False)

        self.assertFalse(result["profile_used"])

    def test_manual_temperature(self):

        result = self.compare(temperature=42)

        self.assertEqual(
            result["weather"]["mode"],
            "manual",
        )

        self.assertEqual(
            result["highlights"]["best_match_id"],
            self.products[0],
        )

    def test_budget(self):

        result = self.compare(
            minimum_budget=2000,
            maximum_budget=4000,
        )

        self.assertEqual(
            result["highlights"]["best_match_id"],
            self.products[0],
        )

    def test_invalid_budget(self):

        with self.assertRaises(ValueError):

            self.compare(
                minimum_budget=9000,
                maximum_budget=1000,
            )

    def test_no_weather(self):

        result = self.compare()

        self.assertIsNone(result["weather"])

    @patch(
        "apps.product_comparison.personalization.get_live_weather"
    )
    def test_weather_failure(self, weather):

        weather.side_effect = WeatherUnavailable(
            "Weather unavailable"
        )

        result = self.compare(city="Sahiwal")

        self.assertIsNone(result["weather"])
        self.assertIsNotNone(result["weather_warning"])

    @patch(
        "apps.product_comparison.personalization.get_live_weather"
    )
    def test_live_weather(self, weather):

        weather.return_value = {
            "city": "Sahiwal",
            "temperature": 35,
            "feels_like": 40,
        }

        result = self.compare(city="Sahiwal")

        self.assertEqual(
            result["recommendation_temperature"],
            40,
        )

    def test_variant_selection(self):

        product = {
            "final_price": "3000",
            "available_colors": ["White", "Black"],
            "variants": [
                {
                    "id": 1,
                    "price": "3000",
                    "size": "S",
                    "color": "White",
                },
                {
                    "id": 2,
                    "price": "3500",
                    "size": "M",
                    "color": "Black",
                },
            ],
        }

        result = select_customer_variant(
            product,
            {
                "preferred_size": "M",
                "favorite_colors": ["Black"],
            },
        )

        self.assertEqual(
            result["selected_variant"]["id"],
            2,
        )

    def test_no_raw_measurements_in_response(self):

        result = self.compare(
            measurements={
                "chest": 98,
                "waist": 84,
            }
        )

        self.assertNotIn("measurements", result)

    def test_missing_size_chart(self):

        result = self.compare()

        self.assertEqual(
            result["products"][0]["size_status"],
            "chart_unavailable",
        )
