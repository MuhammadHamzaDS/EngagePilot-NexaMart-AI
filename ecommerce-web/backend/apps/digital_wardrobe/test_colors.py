
from io import BytesIO

from PIL import Image, ImageDraw

from django.test import SimpleTestCase

from .color_detection import (
    detect_colors,
    nearest,
    color_family,
    hex_to_rgb,
    COLOR_LIBRARY,
)


def sample_photo(
    color="#181818",
    background="#FFFFFF",
):

    image = Image.new(
        "RGB",
        (480, 640),
        background,
    )

    draw = ImageDraw.Draw(image)

    draw.rectangle(
        (90, 75, 389, 564),
        fill=color,
    )

    output = BytesIO()

    image.save(
        output,
        format="WEBP",
        quality=88,
    )

    output.seek(0)

    return output


class WardrobeColorTests(SimpleTestCase):

    def test_black_detection(self):

        result = detect_colors(sample_photo())

        self.assertEqual(
            result["dominant_color"]["name"],
            "Black",
        )

    def test_white_detection(self):

        result = detect_colors(
            sample_photo("#FFFFFF", "#000000")
        )

        self.assertEqual(
            result["dominant_color"]["name"],
            "White",
        )

    def test_maroon_detection(self):

        result = detect_colors(
            sample_photo("#800000")
        )

        self.assertEqual(
            result["dominant_color"]["name"],
            "Maroon",
        )

    def test_navy_detection(self):

        result = detect_colors(
            sample_photo("#14213D")
        )

        self.assertEqual(
            result["dominant_color"]["name"],
            "Navy Blue",
        )

    def test_red_detection(self):

        result = detect_colors(
            sample_photo("#FF0000")
        )

        self.assertEqual(
            result["dominant_color"]["name"],
            "Red",
        )

    def test_green_detection(self):

        result = detect_colors(
            sample_photo("#008000")
        )

        self.assertEqual(
            result["dominant_color"]["name"],
            "Green",
        )

    def test_background_filter(self):

        result = detect_colors(sample_photo())

        self.assertEqual(
            result["method"],
            "border_filtered",
        )

    def test_center_fallback(self):

        result = detect_colors(
            sample_photo("#FFFFFF", "#FFFFFF")
        )

        self.assertEqual(
            result["method"],
            "center",
        )

        self.assertTrue(result["warnings"])

    def test_color_limit(self):

        result = detect_colors(sample_photo())

        self.assertLessEqual(
            len(result["colors"]),
            5,
        )

    def test_valid_hex(self):

        result = detect_colors(sample_photo())

        self.assertRegex(
            result["dominant_color"]["hex"],
            r"^#[0-9A-F]{6}$",
        )

    def test_percentage_range(self):

        result = detect_colors(sample_photo())

        for color in result["colors"]:

            self.assertGreater(color["share"], 0)
            self.assertLessEqual(color["share"], 100)

    def test_matching_colors(self):

        result = detect_colors(sample_photo())

        self.assertEqual(
            len(result["matching_colors"]),
            8,
        )

    def test_matching_scores(self):

        result = detect_colors(sample_photo())

        for item in result["matching_colors"]:

            self.assertGreaterEqual(
                item["score"],
                0,
            )

            self.assertLessEqual(
                item["score"],
                100,
            )

    def test_multicolor(self):

        image = Image.new(
            "RGB",
            (480, 640),
            "white",
        )

        draw = ImageDraw.Draw(image)

        draw.rectangle(
            (90, 75, 389, 564),
            fill="red",
        )

        draw.rectangle(
            (275, 75, 389, 564),
            fill="blue",
        )

        output = BytesIO()

        image.save(output, format="PNG")

        result = detect_colors(output)

        names = {
            item["name"]
            for item in result["colors"]
        }

        self.assertIn("Red", names)
        self.assertIn("Blue", names)

    def test_neutral_family(self):

        self.assertEqual(
            color_family((18, 18, 18)),
            "Neutral",
        )

    def test_blue_family(self):

        self.assertEqual(
            color_family((0, 0, 255)),
            "Blue",
        )

    def test_library(self):

        self.assertGreaterEqual(
            len(COLOR_LIBRARY),
            50,
        )

    def test_hex_conversion(self):

        self.assertEqual(
            hex_to_rgb("#FFFFFF"),
            (255, 255, 255),
        )

    def test_exact_black(self):

        self.assertEqual(
            nearest((0, 0, 0)),
            "Black",
        )

    def test_file_pointer_reset(self):

        file = sample_photo()

        detect_colors(file)

        self.assertEqual(
            file.tell(),
            0,
        )
