from unittest.mock import patch

from django.test import TestCase
from django.contrib.auth import get_user_model
from django.core.cache import cache

from rest_framework.test import APIClient

from .weather import WeatherUnavailable


class FabricAPITests(TestCase):

    base = "/api/fabric-intelligence/"

    def setUp(self):

        cache.clear()

        self.user = get_user_model().objects.create_user(
            username="fabric_api_test",
            email="fabricapi@example.com",
            role="CUSTOMER",
        )

        self.api = APIClient()
        self.api.force_authenticate(self.user)

    def test_authentication(self):

        result = APIClient().get(self.base + "fabrics/")

        self.assertIn(result.status_code, [401, 403])

    def test_fabric_list(self):

        result = self.api.get(self.base + "fabrics/")

        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.data["count"], 20)

    def test_cities(self):

        result = self.api.get(self.base + "cities/")

        self.assertEqual(result.status_code, 200)
        self.assertIn("Sahiwal", result.data["cities"])

    def test_fabric_detail(self):

        result = self.api.get(self.base + "detail/cotton/")

        self.assertEqual(result.status_code, 200)
        self.assertEqual(
            result.data["fabric"]["name"],
            "Cotton",
        )

    def test_unknown_fabric(self):

        result = self.api.get(self.base + "detail/invalid/")

        self.assertEqual(result.status_code, 404)

    def test_comparison(self):

        result = self.api.post(
            self.base + "compare/",
            {
                "first": "Cotton",
                "second": "Lawn",
            },
            format="json",
        )

        self.assertEqual(result.status_code, 200)

    def test_duplicate_comparison(self):

        result = self.api.post(
            self.base + "compare/",
            {
                "first": "Cotton",
                "second": "Cotton",
            },
            format="json",
        )

        self.assertEqual(result.status_code, 400)

    def test_manual_temperature(self):

        result = self.api.post(
            self.base + "recommend/",
            {
                "temperature": 42,
                "season": "SUMMER",
                "occasion": "Everyday",
            },
            format="json",
        )

        self.assertEqual(result.status_code, 200, result.data)

        self.assertEqual(
            result.data["weather"]["mode"],
            "manual",
        )

    def test_without_weather(self):

        result = self.api.post(
            self.base + "recommend/",
            {"fabric": "Cotton"},
            format="json",
        )

        self.assertEqual(result.status_code, 200)
        self.assertIsNone(result.data["weather"])

    def test_invalid_budget(self):

        result = self.api.post(
            self.base + "recommend/",
            {
                "minimum_budget": 10000,
                "maximum_budget": 3000,
            },
            format="json",
        )

        self.assertEqual(result.status_code, 400)

    def test_invalid_city(self):

        result = self.api.get(
            self.base + "weather/?city=InvalidCity"
        )

        self.assertEqual(result.status_code, 400)

    @patch("apps.fabric_intelligence.views.get_live_weather")
    def test_weather_endpoint(self, weather):

        weather.return_value = {
            "city": "Sahiwal",
            "temperature": 35,
            "humidity": 45,
            "mode": "live",
        }

        result = self.api.get(
            self.base + "weather/?city=Sahiwal"
        )

        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.data["weather"]["temperature"], 35)

    @patch("apps.fabric_intelligence.views.get_live_weather")
    def test_weather_failure(self, weather):

        weather.side_effect = WeatherUnavailable(
            "Weather temporarily unavailable."
        )

        result = self.api.get(
            self.base + "weather/?city=Sahiwal"
        )

        self.assertEqual(result.status_code, 503)
        self.assertTrue(
            result.data["manual_temperature_available"]
        )

    def test_private_response(self):

        result = self.api.get(self.base + "fabrics/")

        self.assertIn("no-store", result["Cache-Control"])

    def test_invalid_collection(self):

        result = self.api.post(
            self.base + "recommend/",
            {"collection": "INVALID"},
            format="json",
        )

        self.assertEqual(result.status_code, 400)

    def test_invalid_temperature(self):

        result = self.api.post(
            self.base + "recommend/",
            {"temperature": 1000},
            format="json",
        )

        self.assertEqual(result.status_code, 400)
