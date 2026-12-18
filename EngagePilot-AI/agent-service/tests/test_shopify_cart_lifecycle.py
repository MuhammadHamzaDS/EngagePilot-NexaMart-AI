import asyncio
from types import SimpleNamespace

from app.capabilities.cart_add_item import CartAddItemHandler
from app.connectors.shopify import ShopifyConnectorAdapter


def test_cart_handler_allows_missing_cart_id():
    payload = CartAddItemHandler.validate_input(
        {
            "cart_id": None,
            "item_id": "EngagePilot Test T-Shirt",
            "quantity": 1,
        },
        {"maximum_quantity": 20},
    )

    assert payload["cart_id"] is None
    assert payload["item_id"] == "EngagePilot Test T-Shirt"
    assert payload["quantity"] == 1


def test_shopify_creates_cart_when_cart_id_is_missing():
    async def run():
        adapter = ShopifyConnectorAdapter()

        async def fake_resolve_inventory_item_id(**kwargs):
            return (
                "gid://shopify/ProductVariant/123",
                {"product_title": "EngagePilot Test T-Shirt"},
            )

        captured = {}

        async def fake_graphql_request(**kwargs):
            captured.update(kwargs["request_payload"])
            return {
                "data": {
                    "cartCreate": {
                        "cart": {
                            "id": "gid://shopify/Cart/test-cart",
                            "totalQuantity": 1,
                            "checkoutUrl": "https://example.test/checkouts/1",
                            "lines": {"nodes": []},
                        },
                        "userErrors": [],
                    }
                }
            }

        adapter.resolve_inventory_item_id = fake_resolve_inventory_item_id
        adapter.perform_graphql_request = fake_graphql_request

        result = await adapter.add_cart_item(
            connection=SimpleNamespace(),
            credentials={
                "shop_domain": "engagepilot-test-store.myshopify.com",
                "storefront_access_token": "test-token",
            },
            input_payload={
                "cart_id": None,
                "item_id": "EngagePilot Test T-Shirt",
                "quantity": 1,
            },
            connector_configuration={},
        )

        assert "EngagePilotCartCreate" in captured["query"]
        assert result.output_payload["cart_created"] is True
        assert result.output_payload["cart_id"] == "gid://shopify/Cart/test-cart"

    asyncio.run(run())


def test_shopify_reuses_existing_cart():
    async def run():
        adapter = ShopifyConnectorAdapter()

        async def fake_resolve_inventory_item_id(**kwargs):
            return ("gid://shopify/ProductVariant/123", None)

        captured = {}

        async def fake_graphql_request(**kwargs):
            captured.update(kwargs["request_payload"])
            return {
                "data": {
                    "cartLinesAdd": {
                        "cart": {
                            "id": "gid://shopify/Cart/existing",
                            "totalQuantity": 2,
                            "checkoutUrl": "https://example.test/checkouts/2",
                            "lines": {"nodes": []},
                        },
                        "userErrors": [],
                    }
                }
            }

        adapter.resolve_inventory_item_id = fake_resolve_inventory_item_id
        adapter.perform_graphql_request = fake_graphql_request

        result = await adapter.add_cart_item(
            connection=SimpleNamespace(),
            credentials={
                "shop_domain": "engagepilot-test-store.myshopify.com",
                "storefront_access_token": "test-token",
            },
            input_payload={
                "cart_id": "gid://shopify/Cart/existing",
                "item_id": "gid://shopify/ProductVariant/123",
                "quantity": 1,
            },
            connector_configuration={},
        )

        assert "EngagePilotCartLinesAdd" in captured["query"]
        assert result.output_payload["cart_created"] is False
        assert result.output_payload["cart_id"] == "gid://shopify/Cart/existing"

    asyncio.run(run())
