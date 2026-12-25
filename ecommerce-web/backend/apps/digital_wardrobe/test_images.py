
from io import BytesIO
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PIL import Image

from django.test import TestCase
from django.core.cache import cache
from django.core.files.uploadedfile import (
    SimpleUploadedFile,
)

from rest_framework.test import APIClient

from apps.accounts.models import User

from .models import WardrobeItem

from .image_processing import (
    process_wardrobe_image,
    WardrobeImageError,
)

from .storage import private_storage


def make_image(
    fmt="PNG",
    size=(300, 400),
    color="navy",
):

    image = Image.new(
        "RGB",
        size,
        color,
    )

    output = BytesIO()

    image.save(output, format=fmt)

    return SimpleUploadedFile(
        "clothing." + fmt.lower(),
        output.getvalue(),
        content_type="image/" + fmt.lower(),
    )


class WardrobeProcessingTests(TestCase):

    def test_png(self):

        result = process_wardrobe_image(
            make_image()
        )

        self.assertEqual(
            result["format"],
            "WEBP",
        )

    def test_jpeg(self):

        result = process_wardrobe_image(
            make_image("JPEG")
        )

        self.assertGreater(
            result["processed_bytes"],
            0,
        )

    def test_webp(self):

        result = process_wardrobe_image(
            make_image("WEBP")
        )

        self.assertEqual(
            result["format"],
            "WEBP",
        )

    def test_invalid_image(self):

        with self.assertRaises(WardrobeImageError):

            process_wardrobe_image(
                SimpleUploadedFile(
                    "fake.jpg",
                    b"not an image",
                )
            )

    def test_empty_image(self):

        with self.assertRaises(WardrobeImageError):

            process_wardrobe_image(
                SimpleUploadedFile(
                    "empty.png",
                    b"",
                )
            )

    def test_invalid_format(self):

        with self.assertRaises(WardrobeImageError):

            process_wardrobe_image(
                make_image("BMP")
            )

    def test_small_image(self):

        with self.assertRaises(WardrobeImageError):

            process_wardrobe_image(
                make_image(size=(50, 50))
            )

    def test_resize(self):

        result = process_wardrobe_image(
            make_image(size=(2200, 1800))
        )

        self.assertLessEqual(
            max(result["width"], result["height"]),
            1600,
        )

    def test_upload_limit(self):

        with self.assertRaises(WardrobeImageError):

            process_wardrobe_image(
                SimpleUploadedFile(
                    "large.jpg",
                    b"x" * (10 * 1024 * 1024 + 1),
                )
            )

    def test_exif_removal(self):

        image = Image.new("RGB", (300, 400))

        exif = Image.Exif()
        exif[315] = "Private test metadata"

        output = BytesIO()

        image.save(
            output,
            format="JPEG",
            exif=exif,
        )

        result = process_wardrobe_image(
            SimpleUploadedFile(
                "metadata.jpg",
                output.getvalue(),
            )
        )

        with Image.open(result["file"]) as processed:

            self.assertFalse(
                processed.getexif()
            )


class WardrobeImageAPITests(TestCase):

    def setUp(self):

        cache.clear()

        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)

        self.storage_patch = patch.object(
            private_storage,
            "location",
            self.directory.name,
        )

        self.storage_patch.start()
        self.addCleanup(self.storage_patch.stop)

        self.user = User.objects.create_user(
            username="wardrobe_photo_user",
            email="photo@example.test",
            password="Test_Only_2026!",
            role=User.Role.CUSTOMER,
        )

        self.other = User.objects.create_user(
            username="wardrobe_photo_other",
            email="photoother@example.test",
            password="Test_Only_2026!",
            role=User.Role.CUSTOMER,
        )

        self.item = WardrobeItem.objects.create(
            owner=self.user,
            name="Blue Kurta",
            category="top",
        )

        self.client = APIClient()

        self.client.force_authenticate(
            user=self.user
        )

        self.url = (
            f"/api/digital-wardrobe/"
            f"items/{self.item.pk}/image/"
        )

    def upload(self):

        return self.client.post(
            self.url,
            {"image": make_image()},
            format="multipart",
        )

    def test_upload(self):

        response = self.upload()

        self.assertEqual(
            response.status_code,
            200,
            response.data,
        )

        self.item.refresh_from_db()

        self.assertTrue(
            self.item.image.name.endswith(".webp")
        )

    def test_authenticated_image_access(self):

        self.upload()

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assertEqual(
            response["Content-Type"],
            "image/webp",
        )

        response.close()

    def test_private_cache(self):

        self.upload()

        response = self.client.get(self.url)

        self.assertIn(
            "no-store",
            response["Cache-Control"],
        )

        response.close()

    def test_cross_customer_read(self):

        self.upload()

        self.client.force_authenticate(
            user=self.other
        )

        self.assertEqual(
            self.client.get(self.url).status_code,
            404,
        )

    def test_cross_customer_upload(self):

        self.client.force_authenticate(
            user=self.other
        )

        self.assertEqual(
            self.upload().status_code,
            404,
        )

    def test_cross_customer_delete(self):

        self.upload()

        self.client.force_authenticate(
            user=self.other
        )

        self.assertEqual(
            self.client.delete(self.url).status_code,
            404,
        )

    def test_guest_blocked(self):

        self.client.force_authenticate(user=None)

        self.assertIn(
            self.client.get(self.url).status_code,
            [401, 403],
        )

    def test_missing_image(self):

        self.assertEqual(
            self.client.get(self.url).status_code,
            404,
        )

    def test_missing_upload(self):

        response = self.client.post(
            self.url,
            {},
            format="multipart",
        )

        self.assertEqual(
            response.status_code,
            400,
        )

    def test_image_replacement(self):

        self.upload()
        self.item.refresh_from_db()

        previous = self.item.image.name

        with self.captureOnCommitCallbacks(
            execute=True
        ):
            self.upload()

        self.item.refresh_from_db()

        self.assertNotEqual(
            previous,
            self.item.image.name,
        )

        self.assertFalse(
            private_storage.exists(previous)
        )

    def test_image_delete(self):

        self.upload()
        self.item.refresh_from_db()

        previous = self.item.image.name

        with self.captureOnCommitCallbacks(
            execute=True
        ):
            response = self.client.delete(
                self.url
            )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.item.refresh_from_db()

        self.assertFalse(self.item.image)

        self.assertFalse(
            private_storage.exists(previous)
        )

    def test_public_path_not_returned(self):

        response = self.upload()

        self.assertNotIn(
            "image_url",
            response.data,
        )

        self.assertNotIn(
            "file_path",
            response.data,
        )

    def test_item_delete_cleanup(self):

        self.upload()
        self.item.refresh_from_db()

        previous = self.item.image.name

        with self.captureOnCommitCallbacks(
            execute=True
        ):
            self.item.delete()

        self.assertFalse(
            private_storage.exists(previous)
        )
