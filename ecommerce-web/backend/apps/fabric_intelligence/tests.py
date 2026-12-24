from django.test import SimpleTestCase

from .library import FABRICS
from .engine import (
    get_fabric,
    temperature_category,
    compare_fabrics,
    recommend_fabrics,
)


class FabricEngineTests(SimpleTestCase):

    def test_library_count(self):
        self.assertEqual(len(FABRICS), 20)

    def test_unique_fabrics(self):
        self.assertEqual(
            len({item["name"] for item in FABRICS}),
            20,
        )

    def test_case_insensitive(self):
        self.assertEqual(
            get_fabric(" COTTON ")["name"],
            "Cotton",
        )

    def test_unknown_fabric(self):
        self.assertIsNone(get_fabric("Unknown"))

    def test_hot_weather(self):
        self.assertEqual(temperature_category(40), "HOT")

    def test_cold_weather(self):
        self.assertEqual(temperature_category(5), "COLD")

    def test_invalid_temperature(self):
        with self.assertRaises(ValueError):
            temperature_category(500)

    def test_nan_temperature(self):
        with self.assertRaises(ValueError):
            temperature_category("NaN")

    def test_comparison(self):
        result = compare_fabrics("Cotton", "Lawn")
        self.assertEqual(result["first"]["name"], "Cotton")

    def test_same_fabric(self):
        with self.assertRaises(ValueError):
            compare_fabrics("Cotton", "cotton")

    def test_summer(self):
        result = recommend_fabrics(
            temperature=40,
            season="SUMMER",
        )
        names = [
            item["name"]
            for item in result["recommendations"]
        ]
        self.assertIn("Lawn", names)

    def test_winter(self):
        result = recommend_fabrics(
            temperature=5,
            season="WINTER",
        )
        names = [
            item["name"]
            for item in result["recommendations"]
        ]
        self.assertIn("Wool", names)

    def test_favorite(self):
        result = recommend_fabrics(
            favorites=["Chiffon"]
        )
        self.assertEqual(
            result["recommendations"][0]["name"],
            "Chiffon",
        )

    def test_wedding(self):
        result = recommend_fabrics(
            occasion="Wedding"
        )
        names = [
            item["name"]
            for item in result["recommendations"]
        ]
        self.assertIn("Silk", names)

    def test_limit(self):
        result = recommend_fabrics(limit=3)
        self.assertEqual(
            len(result["recommendations"]),
            3,
        )
