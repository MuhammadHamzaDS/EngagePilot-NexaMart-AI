import asyncio
from types import SimpleNamespace

import pytest

from app.connectors.django_commerce import DjangoCommerceConnectorAdapter
from app.connectors.exceptions import ConnectorInputError


def test_django_cart_add_item_allows_missing_cart_id():
    async def run():
        adapter = DjangoCommerceConnectorAdapter()
        captured = {}

        async def fake_build_remote_url(**kwargs):
            return "http://127.0.0.1:8000/api/integrations/engagepilot/capabilities/cart/add-item/"

        async def fake_perform_json_request(**kwargs):
            captured.update(kwargs)
            return {
                "message": "Item added to the Django Commerce cart successfully.",
                "item_id": "product:1",
                "quantity_added": 1,
                "line_created": True,
                "cart": {
                    "cart_id": "cart:2",
                    "lines": [],
                    "line_count": 1,
                    "total_quantity": 1,
                    "total_amount": "5900.00",
                    "subtotal_amount": "5900.00",
                    "currency": "PKR",
                    "checkout_url": None,
                    "has_more_lines": False,
                },
            }

        adapter.build_remote_url = fake_build_remote_url
        adapter.perform_json_request = fake_perform_json_request

        result = await adapter.add_cart_item(
            connection=SimpleNamespace(id="connection-1", base_url="http://127.0.0.1:8000"),
            credentials={"api_token": "test-token"},
            input_payload={
                "cart_id": None,
                "item_id": "JBL Tune 770NC headphones",
                "quantity": 1,
                "verified_customer_id": "customer:3",
            },
            connector_configuration={},
        )

        assert captured["json_payload"]["cart_id"] is None
        assert captured["json_payload"]["product_id"] == "JBL Tune 770NC headphones"
        assert captured["json_payload"]["verified_customer_id"] == "customer:3"
        assert result.output_payload["cart"]["cart_id"] == "cart:2"

    asyncio.run(run())


def test_django_cart_add_item_preserves_existing_cart_id():
    async def run():
        adapter = DjangoCommerceConnectorAdapter()
        captured = {}

        async def fake_build_remote_url(**kwargs):
            return "http://127.0.0.1:8000/api/integrations/engagepilot/capabilities/cart/add-item/"

        async def fake_perform_json_request(**kwargs):
            captured.update(kwargs)
            return {
                "message": "Item added to the Django Commerce cart successfully.",
                "cart": {"cart_id": "cart:7"},
            }

        adapter.build_remote_url = fake_build_remote_url
        adapter.perform_json_request = fake_perform_json_request

        await adapter.add_cart_item(
            connection=SimpleNamespace(id="connection-1", base_url="http://127.0.0.1:8000"),
            credentials={"api_token": "test-token"},
            input_payload={
                "cart_id": " cart:7 ",
                "item_id": "product:1",
                "quantity": 1,
                "verified_customer_id": "customer:3",
            },
            connector_configuration={},
        )

        assert captured["json_payload"]["cart_id"] == "cart:7"

    asyncio.run(run())


def test_django_cart_add_item_rejects_blank_provided_cart_id():
    async def run():
        adapter = DjangoCommerceConnectorAdapter()

        with pytest.raises(ConnectorInputError):
            await adapter.add_cart_item(
                connection=SimpleNamespace(id="connection-1", base_url="http://127.0.0.1:8000"),
                credentials={"api_token": "test-token"},
                input_payload={
                    "cart_id": "   ",
                    "item_id": "product:1",
                    "quantity": 1,
                    "verified_customer_id": "customer:3",
                },
                connector_configuration={},
            )

    asyncio.run(run())