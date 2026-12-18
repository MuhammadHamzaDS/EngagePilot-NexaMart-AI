import asyncio
from types import SimpleNamespace

from app.services.capability_argument_resolution import (
    CapabilityArgumentResolutionError,
    CapabilityArgumentResolver,
)


def test_cart_add_item_resolves_human_product_before_confirmation():
    async def run():
        resolver = CapabilityArgumentResolver()
        captured = {}

        class FakeAdapter:
            async def search_products(self, **kwargs):
                captured.update(kwargs)
                return SimpleNamespace(
                    output_payload={
                        "products": [
                            {
                                "external_id": "product:1",
                                "title": (
                                    "JBL Tune 770NC Wireless Over Ear "
                                    "Headphones with Adaptive Noise Cancellation"
                                ),
                                "variants": [],
                            }
                        ]
                    }
                )

        async def fake_get_connector_context(session, *, connection_id):
            return (
                SimpleNamespace(id=connection_id),
                SimpleNamespace(key="django-commerce"),
                FakeAdapter(),
                {"api_token": "test-token"},
            )

        resolver.get_connector_context = fake_get_connector_context

        result = await resolver.resolve_cart_add_item(
            None,
            connection_id="connection-1",
            input_payload={
                "item_id": "JBL Tune 770NC headphones",
                "quantity": 1,
            },
            requested_by_type="customer",
            requested_by_id="customer:3",
        )

        assert captured["input_payload"]["query"] == (
            "JBL Tune 770NC headphones"
        )
        assert result["cart_id"] is None
        assert result["item_id"] == "product:1"
        assert result["item_reference"] == "JBL Tune 770NC headphones"
        assert result["quantity"] == 1
        assert result["verified_customer_id"] == "customer:3"
        assert result["identity_source"] == "verified_backend_requester"
        assert result["resolution_source"] == (
            "connected_store_product_search"
        )
        assert "JBL Tune 770NC" in result["resolved_product_title"]

    asyncio.run(run())


def test_cart_add_item_preserves_trusted_existing_identifier_without_search():
    async def run():
        resolver = CapabilityArgumentResolver()

        async def fail_get_connector_context(*args, **kwargs):
            raise AssertionError("Catalog search should not run for trusted IDs.")

        resolver.get_connector_context = fail_get_connector_context

        result = await resolver.resolve_cart_add_item(
            None,
            connection_id="connection-1",
            input_payload={
                "cart_id": "cart:1",
                "item_id": "product:1",
                "quantity": 2,
            },
            requested_by_type="customer",
            requested_by_id="customer:2",
        )

        assert result["cart_id"] == "cart:1"
        assert result["item_id"] == "product:1"
        assert result["quantity"] == 2
        assert result["resolution_source"] == "trusted_item_identifier"

    asyncio.run(run())


def test_cart_add_item_requires_variant_when_catalog_match_has_many_variants():
    async def run():
        resolver = CapabilityArgumentResolver()

        class FakeAdapter:
            async def search_products(self, **kwargs):
                return SimpleNamespace(
                    output_payload={
                        "products": [
                            {
                                "external_id": "product:9",
                                "title": "Demo Shirt",
                                "variants": [
                                    {
                                        "external_id": "variant:1",
                                        "title": "Blue / M",
                                    },
                                    {
                                        "external_id": "variant:2",
                                        "title": "Black / M",
                                    },
                                ],
                            }
                        ]
                    }
                )

        async def fake_get_connector_context(session, *, connection_id):
            return (
                SimpleNamespace(id=connection_id),
                SimpleNamespace(key="django-commerce"),
                FakeAdapter(),
                {"api_token": "test-token"},
            )

        resolver.get_connector_context = fake_get_connector_context

        try:
            await resolver.resolve_cart_add_item(
                None,
                connection_id="connection-1",
                input_payload={
                    "item_id": "Demo Shirt",
                    "quantity": 1,
                },
                requested_by_type="customer",
                requested_by_id="customer:3",
            )
        except CapabilityArgumentResolutionError as exc:
            assert "multiple variants" in str(exc).lower()
        else:
            raise AssertionError("Expected a variant clarification error.")

    asyncio.run(run())