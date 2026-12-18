import pytest

from app.connectors.exceptions import ConnectorInputError
from app.connectors.shopify import ShopifyConnectorAdapter


BASE_PRODUCT = {
    "external_id": "gid://shopify/Product/101",
    "title": "EngagePilot Test T-Shirt",
    "handle": "engagepilot-test-t-shirt",
    "variants": [
        {
            "external_id": "gid://shopify/ProductVariant/201",
            "title": "Default Title",
            "sku": "EP-TSHIRT-001",
            "available": True,
            "options": [],
        }
    ],
}


def test_resolves_exact_product_title() -> None:
    variant_id, metadata = (
        ShopifyConnectorAdapter.resolve_variant_id_from_products(
            item_reference="EngagePilot Test T-Shirt",
            products=[BASE_PRODUCT],
        )
    )

    assert variant_id == "gid://shopify/ProductVariant/201"
    assert metadata["product"]["title"] == "EngagePilot Test T-Shirt"


def test_resolves_exact_sku() -> None:
    variant_id, metadata = (
        ShopifyConnectorAdapter.resolve_variant_id_from_products(
            item_reference="EP-TSHIRT-001",
            products=[BASE_PRODUCT],
        )
    )

    assert variant_id == "gid://shopify/ProductVariant/201"
    assert metadata["variant"]["sku"] == "EP-TSHIRT-001"


def test_resolves_product_and_variant_option() -> None:
    product = {
        **BASE_PRODUCT,
        "variants": [
            {
                "external_id": "gid://shopify/ProductVariant/301",
                "title": "Small / Blue",
                "sku": "EP-S-BLUE",
                "available": True,
                "options": [
                    {"name": "Size", "value": "Small"},
                    {"name": "Color", "value": "Blue"},
                ],
            },
            {
                "external_id": "gid://shopify/ProductVariant/302",
                "title": "Large / Black",
                "sku": "EP-L-BLACK",
                "available": True,
                "options": [
                    {"name": "Size", "value": "Large"},
                    {"name": "Color", "value": "Black"},
                ],
            },
        ],
    }

    variant_id, metadata = (
        ShopifyConnectorAdapter.resolve_variant_id_from_products(
            item_reference=(
                "EngagePilot Test T-Shirt Large Black"
            ),
            products=[product],
        )
    )

    assert variant_id == "gid://shopify/ProductVariant/302"
    assert metadata["variant"]["sku"] == "EP-L-BLACK"


def test_requests_variant_when_product_is_ambiguous() -> None:
    product = {
        **BASE_PRODUCT,
        "variants": [
            {
                "external_id": "gid://shopify/ProductVariant/301",
                "title": "Small",
                "sku": "EP-S",
                "available": True,
                "options": [
                    {"name": "Size", "value": "Small"},
                ],
            },
            {
                "external_id": "gid://shopify/ProductVariant/302",
                "title": "Large",
                "sku": "EP-L",
                "available": True,
                "options": [
                    {"name": "Size", "value": "Large"},
                ],
            },
        ],
    }

    with pytest.raises(
        ConnectorInputError,
        match="multiple variants",
    ):
        ShopifyConnectorAdapter.resolve_variant_id_from_products(
            item_reference="EngagePilot Test T-Shirt",
            products=[product],
        )


def test_reports_product_not_found() -> None:
    with pytest.raises(
        ConnectorInputError,
        match="No Shopify product matched",
    ):
        ShopifyConnectorAdapter.resolve_variant_id_from_products(
            item_reference="Missing Product",
            products=[],
        )
