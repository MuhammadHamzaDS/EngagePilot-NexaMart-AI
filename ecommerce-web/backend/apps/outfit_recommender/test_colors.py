
from unittest import TestCase

from .colors import (
    PALETTE,
    resolve_color,
    harmony,
    color_compatibility,
    rank_colors,
)


class ColorHarmonyTests(TestCase):

    def test_black_white(self):
        self.assertEqual(
            harmony("Black", "White")["score"],
            98,
        )

    def test_maroon_beige(self):
        self.assertEqual(
            harmony("Maroon", "Beige")["score"],
            92,
        )

    def test_case_insensitive(self):
        self.assertEqual(
            resolve_color("BLACK"),
            "#000000",
        )

    def test_color_alias(self):
        self.assertEqual(
            resolve_color("gray"),
            resolve_color("grey"),
        )

    def test_short_hex(self):
        self.assertEqual(
            resolve_color("#fff"),
            "#FFFFFF",
        )

    def test_custom_hex(self):
        self.assertEqual(
            resolve_color("Custom", "#123456"),
            "#123456",
        )

    def test_invalid_color(self):
        self.assertIsNone(
            resolve_color("unknown shade"),
        )

    def test_missing_color(self):
        self.assertIsNone(
            harmony(None, "Black")["score"],
        )

    def test_same_color(self):
        self.assertEqual(
            harmony("Black", "Black")["rule"],
            "same_color",
        )

    def test_complementary(self):
        self.assertEqual(
            harmony("#FF0000", "#00FFFF")["rule"],
            "complementary",
        )

    def test_symmetry(self):
        for first in PALETTE:
            for second in PALETTE:
                self.assertEqual(
                    harmony(first, second)["score"],
                    harmony(second, first)["score"],
                )

    def test_score_range(self):
        for first in PALETTE:
            for second in PALETTE:
                score = harmony(first, second)["score"]
                self.assertGreaterEqual(score, 0)
                self.assertLessEqual(score, 100)

    def test_rank_unknown_last(self):
        result = rank_colors(
            "Black",
            ["Unknown Shade", "White", "Grey"],
        )

        self.assertEqual(
            result[-1]["color"],
            "Unknown Shade",
        )

    def test_unknown_not_assessed(self):
        self.assertFalse(
            color_compatibility(
                "Black",
                None,
            )["assessed"]
        )

    def test_empty_candidates(self):
        self.assertEqual(
            rank_colors("Black", []),
            [],
        )
