from decimal import Decimal
from types import SimpleNamespace
from django.test import SimpleTestCase

from .engine import normalize_measurements, recommend_size


def chart(size, low, high, order, verified=True):

    return SimpleNamespace(
        size=SimpleNamespace(
            value=size,
            display_order=order,
            is_active=True,
        ),
        size_id=order,
        chest_min_cm=Decimal(str(low)),
        chest_max_cm=Decimal(str(high)),
        waist_min_cm=Decimal("70"),
        waist_max_cm=Decimal("100"),
        is_active=True,
        is_verified=verified,
    )


class SizeRecommendationTests(SimpleTestCase):

    def setUp(self):

        self.charts = [
            chart("S", 86, 94, 1),
            chart("M", 94, 102, 2),
            chart("L", 102, 110, 3),
            chart("XL", 110, 118, 4),
        ]

    def test_medium(self):
        result = recommend_size(
            charts=self.charts,
            measurements={"chest": 98, "waist": 85},
        )
        self.assertEqual(result["recommended_size"], "M")

    def test_large(self):
        result = recommend_size(
            charts=self.charts,
            measurements={"chest": 106, "waist": 85},
        )
        self.assertEqual(result["recommended_size"], "L")

    def test_inches(self):
        result = recommend_size(
            charts=self.charts,
            measurements={"chest": 39, "waist": 33},
            unit="in",
        )
        self.assertEqual(result["recommended_size"], "M")

    def test_missing_measurements(self):
        result = recommend_size(
            charts=self.charts,
            measurements={"chest": 98},
        )
        self.assertEqual(result["status"], "missing_measurements")
        self.assertIn("waist", result["required_measurements"])

    def test_no_chart(self):
        result = recommend_size(
            charts=[],
            measurements={"chest": 98},
        )
        self.assertEqual(result["status"], "chart_unavailable")

    def test_unverified_chart(self):
        result = recommend_size(
            charts=[chart("M", 94, 102, 2, False)],
            measurements={"chest": 98, "waist": 85},
        )
        self.assertEqual(result["status"], "chart_unavailable")

    def test_out_of_range(self):
        result = recommend_size(
            charts=self.charts,
            measurements={"chest": 130, "waist": 85},
        )
        self.assertEqual(result["status"], "outside_chart")

    def test_alternative_size(self):
        result = recommend_size(
            charts=self.charts,
            measurements={"chest": 102, "waist": 85},
        )
        self.assertEqual(result["recommended_size"], "M")
        self.assertIn("L", result["alternative_sizes"])

    def test_negative_measurement(self):
        with self.assertRaises(ValueError):
            normalize_measurements({"chest": -10})

    def test_invalid_unit(self):
        with self.assertRaises(ValueError):
            normalize_measurements({"chest": 98}, "feet")

    def test_nonfinite_measurement(self):
        with self.assertRaises(ValueError):
            normalize_measurements({"chest": "NaN"})

    def test_empty_measurements(self):
        result = recommend_size(
            charts=self.charts,
            measurements={},
        )
        self.assertEqual(result["status"], "missing_measurements")
