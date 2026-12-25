
from unittest import TestCase

from .engine import (
    detect_role,
    gender_compatible,
    evaluate_candidate,
    style_compatible,
)


def sample(product_id, role, gender="MEN"):

    return {
        "id": product_id,
        "role": role,
        "gender": gender,
        "stock": 10,
        "clothing_type": "EASTERN",
        "season": "ALL_SEASON",
        "options": [{
            "variant_id": product_id,
            "color": "White",
            "color_code": "#FFFFFF",
            "stock": 10,
        }],
    }


class OutfitEngineTests(TestCase):

    def test_kurta(self):
        self.assertEqual(
            detect_role(
                "Classic Black Kurta",
                "men-eastern-wear",
            ),
            "top",
        )

    def test_shalwar_kameez(self):
        self.assertEqual(
            detect_role(
                "Premium Shalwar Kameez",
                "men-eastern-wear",
            ),
            "full_outfit",
        )

    def test_lawn_suit(self):
        self.assertEqual(
            detect_role(
                "Embroidered Lawn Suit",
                "women-eastern-wear",
            ),
            "full_outfit",
        )

    def test_jeans(self):
        self.assertEqual(
            detect_role(
                "Classic Denim Jeans",
                "fashion-clothing",
            ),
            "bottom",
        )

    def test_footwear(self):
        self.assertEqual(
            detect_role(
                "Formal Leather Shoes",
                "shoes-footwear",
            ),
            "footwear",
        )

    def test_electronics_excluded(self):
        self.assertIsNone(
            detect_role(
                "Smart Watch Pro",
                "electronics",
            )
        )

    def test_unknown_excluded(self):
        self.assertIsNone(
            detect_role(
                "Unknown Item",
                "fashion-clothing",
            )
        )

    def test_men_women(self):
        self.assertFalse(
            gender_compatible("MEN", "WOMEN")
        )

    def test_kids_adults(self):
        self.assertFalse(
            gender_compatible("KIDS", "MEN")
        )

    def test_unisex(self):
        self.assertTrue(
            gender_compatible("MEN", "UNISEX")
        )

    def test_kids_unknown(self):
        self.assertFalse(
            gender_compatible("KIDS", "")
        )

    def test_style(self):
        self.assertTrue(
            style_compatible("EASTERN", "EASTERN")
        )

    def test_duplicate(self):
        self.assertIsNone(
            evaluate_candidate(
                sample(1, "top"),
                sample(1, "bottom"),
                {"color": "Black"},
            )
        )

    def test_same_role(self):
        self.assertIsNone(
            evaluate_candidate(
                sample(1, "top"),
                sample(2, "top"),
                {"color": "Black"},
            )
        )

    def test_out_of_stock(self):
        candidate = sample(2, "bottom")
        candidate["stock"] = 0

        self.assertIsNone(
            evaluate_candidate(
                sample(1, "top"),
                candidate,
                {"color": "Black"},
            )
        )

    def test_valid_pair(self):
        result = evaluate_candidate(
            sample(1, "top"),
            sample(2, "bottom"),
            {"color": "Black"},
        )

        self.assertIsNotNone(result)
        self.assertEqual(result["match_score"], 99.4)
        self.assertEqual(
            result["color_match"]["score"],
            98,
        )

    def test_missing_color(self):
        result = evaluate_candidate(
            sample(1, "top"),
            sample(2, "bottom"),
            {"color": None},
        )

        self.assertFalse(
            result["color_match"]["assessed"]
        )

    def test_full_outfit_excludes_bottom(self):
        self.assertIsNone(
            evaluate_candidate(
                sample(1, "full_outfit"),
                sample(2, "bottom"),
                {"color": "Black"},
            )
        )
