
from unittest import TestCase
from unittest.mock import patch
from decimal import Decimal

from .intelligence import (
    parse_money,
    temperature_value,
    occasion_score,
    weather_score,
    weighted_score,
    resolve_weather,
    build_looks,
    selected_option,
)


def candidate(pk, price, score=90):

    return {
        "id": pk,
        "price": str(price),
        "gender": "MEN",
        "intelligence_score": score,
    }


class IntelligenceTests(TestCase):

    def setUp(self):

        self.base = {
            "id": 19,
            "role": "top",
            "gender": "MEN",
        }

        self.option = {
            "price": "3499.00",
        }

        self.groups = {
            "bottom": [
                candidate(25, 1999),
            ],
            "footwear": [
                candidate(28, 4499),
            ],
        }

    def test_price(self):
        self.assertEqual(
            parse_money("3499"),
            Decimal("3499.00"),
        )

    def test_negative_budget(self):
        with self.assertRaises(ValueError):
            parse_money(-1)

    def test_invalid_budget(self):
        with self.assertRaises(ValueError):
            parse_money("invalid")

    def test_nan_budget(self):
        with self.assertRaises(ValueError):
            parse_money("NaN")

    def test_invalid_temperature(self):
        with self.assertRaises(ValueError):
            temperature_value(80)

    def test_manual_weather(self):
        result = resolve_weather(
            temperature=35
        )
        self.assertEqual(
            result["temperature"], 35
        )

    def test_manual_priority(self):
        result = resolve_weather(
            city="Sahiwal",
            temperature=25,
        )
        self.assertEqual(
            result["mode"], "manual"
        )

    def test_no_weather(self):
        self.assertIsNone(
            resolve_weather()["temperature"]
        )

    def test_weather_failure(self):

        with patch(
            "apps.outfit_recommender.intelligence.get_live_weather",
            side_effect=RuntimeError("offline"),
        ):
            weather = resolve_weather(city="Sahiwal")

        self.assertEqual(
            weather["mode"],
            "unavailable",
        )

    def test_eid_matching(self):

        score = occasion_score(
            {
                "name": "White Cotton Shalwar",
                "fabric": "Cotton",
            },
            "eid",
        )

        self.assertGreaterEqual(score, 90)

    def test_summer_cotton(self):

        score = weather_score(
            {
                "role": "top",
                "fabric": "Cotton",
                "season": "ALL_SEASON",
            },
            38,
        )

        self.assertEqual(score, 95)

    def test_summer_wool(self):

        score = weather_score(
            {
                "role": "top",
                "fabric": "Wool",
            },
            40,
        )

        self.assertEqual(score, 20)

    def test_unknown_weather_score(self):
        self.assertIsNone(
            weather_score({}, None)
        )

    def test_weighted_score(self):
        self.assertEqual(
            weighted_score(90, None, None),
            90,
        )

    def test_complete_price(self):

        looks = build_looks(
            self.base,
            self.option,
            self.groups,
            maximum_budget=12000,
        )

        self.assertEqual(
            looks[0]["total_price"],
            "9997.00",
        )

        self.assertEqual(
            looks[0]["remaining_budget"],
            "2003.00",
        )

    def test_over_budget(self):

        looks = build_looks(
            self.base,
            self.option,
            self.groups,
            maximum_budget=9000,
        )

        self.assertEqual(looks, [])

    def test_exact_budget(self):

        looks = build_looks(
            self.base,
            self.option,
            self.groups,
            maximum_budget=9997,
        )

        self.assertEqual(len(looks), 1)

    def test_invalid_range(self):

        with self.assertRaises(ValueError):

            build_looks(
                self.base,
                self.option,
                self.groups,
                maximum_budget=5000,
                minimum_budget=10000,
            )

    def test_missing_footwear(self):

        looks = build_looks(
            self.base,
            self.option,
            {"bottom": self.groups["bottom"]},
        )

        self.assertEqual(looks, [])

    def test_duplicate_product(self):

        groups = {
            "bottom": [candidate(25, 1000)],
            "footwear": [candidate(25, 2000)],
        }

        self.assertEqual(
            build_looks(
                self.base,
                self.option,
                groups,
            ),
            [],
        )

    def test_alternatives(self):

        self.groups["bottom"].append(
            candidate(26, 2499, 80)
        )

        looks = build_looks(
            self.base,
            self.option,
            self.groups,
        )

        self.assertEqual(len(looks), 2)

        self.assertGreater(
            looks[0]["score"],
            looks[1]["score"],
        )

    def test_variant_price(self):

        item = {
            "options": [
                {
                    "variant_id": 1,
                    "price": "3000",
                },
                {
                    "variant_id": 2,
                    "price": "4000",
                },
            ],
        }

        result = selected_option(item, 2)

        self.assertEqual(
            result["price"],
            "4000",
        )

    def test_ambiguous_variant(self):

        item = {
            "options": [
                {
                    "variant_id": 1,
                    "price": "3000",
                },
                {
                    "variant_id": 2,
                    "price": "4000",
                },
            ],
        }

        with self.assertRaises(ValueError):
            selected_option(item)
