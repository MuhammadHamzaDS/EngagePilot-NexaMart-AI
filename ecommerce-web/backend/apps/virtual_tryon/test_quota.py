import os

from datetime import date
from unittest.mock import Mock, patch

from django.test import TestCase

from .quota import usage, limited_generate
from .services import TryOnError


@patch.dict(
    os.environ,
    TRYON_SITE_DAILY="3",
    TRYON_USER_DAILY="2",
)
class QuotaTests(TestCase):

    def setUp(self):
        self.provider = Mock(
            return_value="preview"
        )

    def call(self, uid=1):
        return limited_generate(
            uid,
            self.provider,
            "person",
            "garment",
        )

    def test_user_limit(self):
        self.call()
        self.call()

        with self.assertRaises(TryOnError) as e:
            self.call()

        self.assertEqual(e.exception.status, 429)
        self.assertEqual(self.provider.call_count, 2)

        self.assertEqual(
            self.call(2),
            "preview",
        )

    def test_site_limit(self):
        for uid in (1, 2, 3):
            self.call(uid)

        with self.assertRaises(TryOnError):
            self.call(4)

        self.assertEqual(
            usage(4)["remaining"],
            0,
        )

        self.assertEqual(
            self.provider.call_count,
            3,
        )

    def test_failure_refund(self):
        self.provider.side_effect = TryOnError(
            "pose",
            422,
        )

        with self.assertRaises(TryOnError):
            self.call()

        self.assertEqual(
            usage(1)["used"],
            0,
        )

        self.provider.side_effect = None

        for uid in (1, 1, 2):
            self.call(uid)

    def test_provider_busy(self):
        self.provider.side_effect = TryOnError(
            "busy",
            429,
            30,
        )

        with self.assertRaises(TryOnError):
            self.call()

        self.assertEqual(
            usage(1)["used"],
            0,
        )

    def test_unknown(self):
        self.provider.side_effect = TryOnError(
            "timeout",
            504,
            120,
        )

        with self.assertRaises(TryOnError):
            self.call()

        self.assertEqual(
            usage(1)["remaining"],
            1,
        )

    def test_next_day(self):
        with patch(
            "apps.virtual_tryon.quota.today",
            return_value=date(2026, 12, 26),
        ):
            self.call()
            self.call()

        with patch(
            "apps.virtual_tryon.quota.today",
            return_value=date(2026, 12, 27),
        ):
            self.assertEqual(
                usage(1)["remaining"],
                2,
            )

    def test_pause(self):
        os.environ["TRYON_SITE_DAILY"] = "0"

        with self.assertRaises(TryOnError):
            self.call()

        self.provider.assert_not_called()
