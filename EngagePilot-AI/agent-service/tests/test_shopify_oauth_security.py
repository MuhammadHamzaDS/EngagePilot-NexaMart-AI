import os

os.environ.setdefault(
    "DATABASE_URL",
    "postgresql+asyncpg://user:password@localhost:5432/engagepilot_test",
)
os.environ.setdefault(
    "CREDENTIAL_ENCRYPTION_KEY",
    "MDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDA=",
)
os.environ.setdefault(
    "JWT_SECRET_KEY",
    "0123456789abcdef0123456789abcdef0123456789abcdef",
)
os.environ.setdefault("SHOPIFY_CLIENT_ID", "test-client-id")
os.environ.setdefault("SHOPIFY_CLIENT_SECRET", "test-client-secret")
os.environ.setdefault(
    "SHOPIFY_OAUTH_REDIRECT_URI",
    "https://api.example.com/api/v1/connectors/shopify/callback/",
)

import hmac
import unittest
from datetime import UTC, datetime
from hashlib import sha256
from urllib.parse import parse_qsl, urlencode

from app.connectors.shopify_oauth import (
    ShopifyOAuthValidationError,
    shopify_oauth_client,
)
from app.core.config import settings


class ShopifyOAuthSecurityTests(unittest.TestCase):
    """Verify the pure security helpers used by the OAuth flow."""

    def setUp(self) -> None:
        settings.shopify_client_id = "test-client-id"
        settings.shopify_client_secret = type(
            settings.shopify_client_secret
        )("test-client-secret")
        settings.shopify_oauth_redirect_uri = (
            "https://api.example.com/api/v1/"
            "connectors/shopify/callback/"
        )
        settings.shopify_oauth_require_state_cookie = True
        settings.shopify_oauth_timestamp_tolerance_seconds = 300

    def test_normalizes_permanent_shopify_domain(self) -> None:
        self.assertEqual(
            shopify_oauth_client.normalize_shop_domain(
                "https://Hamza-Fashion.myshopify.com/"
            ),
            "hamza-fashion.myshopify.com",
        )

    def test_rejects_non_shopify_or_unsafe_store_urls(self) -> None:
        invalid_values = [
            "https://example.com",
            "https://store.myshopify.com/admin",
            "https://user:password@store.myshopify.com",
            "https://store.myshopify.com:8443",
            "https://store.myshopify.com?redirect=evil",
        ]

        for value in invalid_values:
            with self.subTest(value=value):
                with self.assertRaises(
                    ShopifyOAuthValidationError
                ):
                    shopify_oauth_client.normalize_shop_domain(value)

    def test_signed_state_cookie_matches_only_the_same_state(self) -> None:
        state = "secure-random-state-value"
        cookie = shopify_oauth_client.sign_state_cookie(state)

        shopify_oauth_client.verify_state_cookie(
            state=state,
            signed_cookie=cookie,
        )

        with self.assertRaises(ShopifyOAuthValidationError):
            shopify_oauth_client.verify_state_cookie(
                state="different-state-value",
                signed_cookie=cookie,
            )

    def test_callback_hmac_accepts_valid_signature(self) -> None:
        unsigned_query = urlencode(
            sorted(
                [
                    ("code", "one-time-code"),
                    ("host", "c3RvcmUubXlzaG9waWZ5LmNvbQ"),
                    ("shop", "store.myshopify.com"),
                    ("state", "secure-random-state-value"),
                    ("timestamp", "1770000000"),
                ]
            )
        )
        signature = hmac.new(
            b"test-client-secret",
            unsigned_query.encode("utf-8"),
            sha256,
        ).hexdigest()

        raw_query = f"{unsigned_query}&hmac={signature}"
        shopify_oauth_client.verify_callback_hmac(raw_query)

    def test_callback_hmac_rejects_tampering(self) -> None:
        unsigned_query = urlencode(
            sorted(
                [
                    ("code", "one-time-code"),
                    ("shop", "store.myshopify.com"),
                    ("state", "secure-random-state-value"),
                    ("timestamp", "1770000000"),
                ]
            )
        )
        signature = hmac.new(
            b"test-client-secret",
            unsigned_query.encode("utf-8"),
            sha256,
        ).hexdigest()

        tampered_items = dict(parse_qsl(unsigned_query))
        tampered_items["shop"] = "attacker.myshopify.com"
        tampered_query = urlencode(sorted(tampered_items.items()))

        with self.assertRaises(ShopifyOAuthValidationError):
            shopify_oauth_client.verify_callback_hmac(
                f"{tampered_query}&hmac={signature}"
            )

    def test_callback_timestamp_rejects_stale_requests(self) -> None:
        current_timestamp = str(int(datetime.now(UTC).timestamp()))
        shopify_oauth_client.verify_callback_timestamp(
            current_timestamp
        )

        stale_timestamp = str(
            int(datetime.now(UTC).timestamp()) - 3600
        )

        with self.assertRaises(ShopifyOAuthValidationError):
            shopify_oauth_client.verify_callback_timestamp(
                stale_timestamp
            )

    def test_authorization_url_uses_offline_flow_parameters(self) -> None:
        authorization_url = (
            shopify_oauth_client.build_authorization_url(
                shop_domain="store.myshopify.com",
                state="secure-random-state-value",
                scopes=("read_inventory", "read_products"),
            )
        )

        self.assertIn(
            "https://store.myshopify.com/admin/oauth/authorize?",
            authorization_url,
        )
        self.assertIn("client_id=test-client-id", authorization_url)
        self.assertIn("state=secure-random-state-value", authorization_url)
        self.assertNotIn("grant_options", authorization_url)


if __name__ == "__main__":
    unittest.main()
