
from decimal import Decimal
from types import SimpleNamespace

from django.test import SimpleTestCase

from .shopping import (
    money,
    normalize,
    filter_options,
    score_option,
    color_score,
    weather_score,
    recommend_shopping,
)


class WardrobeShoppingTests(SimpleTestCase):

    def setUp(self):

        self.option = {
            "variant_id": 1,
            "size": "M",
            "color": "White",
            "color_code": "#FFFFFF",
            "price": "1999.00",
            "stock": 5,
        }

        self.owned = [{
            "color_name": "Black",
            "color_hex": "#000000",
            "clothing_type": "EASTERN",
        }]

        self.candidate = {
            "season": "SUMMER",
            "fabric": "Cotton",
            "clothing_type": "EASTERN",
        }

    def test_money(self):
        self.assertEqual(money("1999.00"), Decimal("1999"))

    def test_negative_money(self):
        with self.assertRaises(ValueError):
            money("-1")

    def test_invalid_money(self):
        with self.assertRaises(ValueError):
            money("invalid")

    def test_nan(self):
        with self.assertRaises(ValueError):
            money("NaN")

    def test_infinity(self):
        with self.assertRaises(ValueError):
            money("Infinity")

    def test_normalization(self):
        self.assertEqual(normalize(" WHITE "), "white")

    def test_available(self):
        self.assertEqual(
            len(filter_options([self.option])),1
        )

    def test_out_of_stock(self):
        option = {**self.option,"stock":0}
        self.assertEqual(filter_options([option]),[])

    def test_negative_stock(self):
        option = {**self.option,"stock":-5}
        self.assertEqual(filter_options([option]),[])

    def test_budget_exceeded(self):
        self.assertEqual(
            filter_options([self.option],budget=1000),
            [],
        )

    def test_budget_exact(self):
        self.assertEqual(
            len(filter_options([self.option],budget=1999)),
            1,
        )

    def test_size_match(self):
        self.assertEqual(
            len(filter_options([self.option],size="m")),
            1,
        )

    def test_size_missing(self):
        self.assertEqual(
            filter_options([self.option],size="XL"),
            [],
        )

    def test_invalid_price(self):
        option = {**self.option,"price":"invalid"}
        self.assertEqual(filter_options([option]),[])

    def test_empty_options(self):
        self.assertEqual(filter_options([]),[])

    def test_color_match(self):
        score,reasons = color_score(
            self.owned,
            self.option,
        )
        self.assertGreater(score,80)

    def test_no_color(self):
        score,reasons = color_score([],self.option)
        self.assertIsNone(score)

    def test_summer(self):
        self.assertEqual(weather_score("SUMMER",35),100)

    def test_winter(self):
        self.assertEqual(weather_score("WINTER",8),100)

    def test_all_season(self):
        self.assertEqual(
            weather_score("ALL_SEASON",25),85
        )

    def test_no_weather(self):
        self.assertIsNone(weather_score("WINTER",None))

    def test_invalid_temperature(self):
        with self.assertRaises(ValueError):
            weather_score("SUMMER",100)

    def test_score_range(self):
        result = score_option(
            self.owned,
            self.candidate,
            self.option,
        )
        self.assertGreaterEqual(result["score"],0)
        self.assertLessEqual(result["score"],100)

    def test_missing_color_penalty(self):
        result = score_option(
            [],
            self.candidate,
            self.option,
        )
        self.assertLessEqual(result["score"],70)

    def test_preferred_fabric(self):
        result = score_option(
            self.owned,
            self.candidate,
            self.option,
            {"favorite_fabrics":["Cotton"]},
        )
        self.assertIn(
            "Matches a preferred fabric.",
            result["reasons"],
        )

    def test_preferred_color(self):
        result = score_option(
            self.owned,
            self.candidate,
            self.option,
            {"favorite_colors":["white"]},
        )
        self.assertIn(
            "Matches a favorite color.",
            result["reasons"],
        )

    def test_anonymous_user(self):
        user = SimpleNamespace(is_authenticated=False)

        with self.assertRaises(PermissionError):
            recommend_shopping(user=user)

    def test_admin_user(self):
        user = SimpleNamespace(
            is_authenticated=True,
            role="ADMIN",
        )

        with self.assertRaises(PermissionError):
            recommend_shopping(user=user)

    def test_invalid_category(self):
        user = SimpleNamespace(
            is_authenticated=True,
            role="CUSTOMER",
        )

        with self.assertRaises(ValueError):
            recommend_shopping(
                user=user,
                category="electronics",
            )

    def test_invalid_gender(self):
        user = SimpleNamespace(
            is_authenticated=True,
            role="CUSTOMER",
        )

        with self.assertRaises(ValueError):
            recommend_shopping(
                user=user,
                gender="INVALID",
            )
