from unittest.mock import Mock, patch
from types import SimpleNamespace

from django.test import TestCase

from rest_framework.test import (
    APIRequestFactory,
    force_authenticate,
)

from .monitor import Monitor
from .quota import limited_generate, usage
from .services import TryOnError


@patch(
    "apps.virtual_tryon.monitor.balance",
    return_value=10,
)
class MonitorTests(TestCase):

    def call(self, role="ADMIN", data=None):

        factory = APIRequestFactory()

        request = (
            factory.get("/")
            if data is None
            else factory.patch(
                "/",
                data,
                format="json",
            )
        )

        if role:
            force_authenticate(
                request,
                user=SimpleNamespace(
                    pk=1,
                    role=role,
                    is_active=True,
                    is_authenticated=True,
                ),
            )

        return Monitor.as_view()(request)

    def test_access(self, mock):

        for role in (
            None,
            "CUSTOMER",
            "ORDER_MANAGER",
            "SUPPORT_AGENT",
        ):
            for data in (None, {}):

                self.assertIn(
                    self.call(
                        role,
                        data,
                    ).status_code,
                    (401, 403),
                )

        mock.assert_not_called()

    def test_tracking(self, mock):

        limited_generate(
            1,
            Mock(return_value="image"),
        )

        for wait in (0, 120):

            with self.assertRaises(TryOnError):
                limited_generate(
                    2,
                    Mock(
                        side_effect=TryOnError(
                            "error",
                            502,
                            wait,
                        )
                    ),
                )

        data = self.call().data

        self.assertEqual(
            data["used_today"],
            2,
        )

        self.assertEqual(
            data["estimated_usd_30d"],
            "0.075",
        )

        self.assertEqual(
            [
                x["outcome"]
                for x in data["recent"]
            ],
            ["unknown", "failed", "completed"],
        )

    def test_controls(self, mock):

        data = dict(
            enabled=False,
            site_limit=10,
            user_limit=2,
            low_balance=15,
        )

        self.assertEqual(
            self.call(data=data).status_code,
            200,
        )

        provider = Mock()

        with self.assertRaises(TryOnError):
            limited_generate(1, provider)

        provider.assert_not_called()

        self.assertEqual(
            usage(1)["remaining"],
            0,
        )

        data.update(
            enabled=True,
            user_limit=1,
        )

        self.call(data=data)

        self.assertEqual(
            usage(1)["remaining"],
            1,
        )

        self.assertTrue(
            self.call().data["low"]
        )

        data.update(user_limit=-1)

        self.assertEqual(
            self.call(data=data).status_code,
            400,
        )

    def test_unavailable(self, mock):

        mock.return_value = None

        self.assertIsNone(
            self.call().data["low"]
        )
