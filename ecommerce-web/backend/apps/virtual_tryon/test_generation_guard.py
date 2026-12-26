import os
import json
import uuid

from unittest.mock import patch, MagicMock

from django.test import SimpleTestCase, override_settings
from django.core.cache import cache

from .generation_guard import (
    acquire, finish, remaining, cache_key,
)
from .services import generate_tryon, TryOnError


@override_settings(
    CACHES={
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "tryon-isolated-test",
        }
    }
)
class GenerationGuardTests(SimpleTestCase):

    def setUp(self):
        self.user = uuid.uuid4().hex

    def tearDown(self):
        cache.delete(cache_key(self.user))

    def test_acquire(self):
        self.assertTrue(acquire(self.user))

    def test_duplicate(self):
        acquire(self.user)
        self.assertIsNone(acquire(self.user))

    def test_confirmed_failure(self):
        token = acquire(self.user)
        finish(self.user, token, 0)
        self.assertTrue(acquire(self.user))

    def test_success_cooldown(self):
        token = acquire(self.user)
        finish(self.user, token, 30)
        self.assertGreater(remaining(self.user), 0)
        self.assertLessEqual(remaining(self.user), 30)

    def test_uncertain_result(self):
        token = acquire(self.user)
        finish(self.user, token, 120)
        self.assertIsNone(acquire(self.user))

    def test_wrong_token(self):
        acquire(self.user)
        finish(self.user, "wrong-token", 0)
        self.assertIsNone(acquire(self.user))

    def test_empty(self):
        self.assertEqual(remaining(self.user), 0)


class ProviderTests(SimpleTestCase):

    def response(self, body):
        result = MagicMock()
        result.__enter__.return_value.read.return_value = (
            json.dumps(body).encode()
        )
        return result

    @patch.dict(os.environ, {"FASHN_API_KEY": "offline-test"})
    @patch("apps.virtual_tryon.services.urlopen")
    def test_completed(self, request):
        image = "data:image/jpeg;base64,YWJj"

        request.side_effect = [
            self.response({"id": "test-job"}),
            self.response({
                "status": "completed",
                "output": [image],
            }),
        ]

        self.assertEqual(
            generate_tryon("person", "garment"),
            image,
        )

    @patch.dict(os.environ, {"FASHN_API_KEY": "offline-test"})
    @patch("apps.virtual_tryon.services.urlopen")
    def test_pose_failure(self, request):
        request.side_effect = [
            self.response({"id": "test-job"}),
            self.response({
                "status": "failed",
                "error": {"name": "PoseError"},
            }),
        ]

        with self.assertRaises(TryOnError) as context:
            generate_tryon("person", "garment")

        self.assertEqual(context.exception.wait, 0)
        self.assertIn("pose", str(context.exception))

    @patch.dict(os.environ, {"FASHN_API_KEY": "offline-test"})
    @patch("apps.virtual_tryon.services.urlopen")
    def test_timeout(self, request):
        request.side_effect = TimeoutError()

        with self.assertRaises(TryOnError) as context:
            generate_tryon("person", "garment")

        self.assertEqual(context.exception.wait, 120)
        self.assertEqual(request.call_count, 1)
