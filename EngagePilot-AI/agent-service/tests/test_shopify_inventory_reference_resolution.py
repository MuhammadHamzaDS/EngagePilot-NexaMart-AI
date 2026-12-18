import pytest

from app.connectors.exceptions import ConnectorInputError
from app.connectors.shopify import ShopifyConnectorAdapter


SINGLE_VARIANT_PRODUCT = {
    "external_id": "gid://shopify/Product/101",
    "title": "EngagePilot Test T-Shirt",
    "handle": "engagepilot-test-t-shirt",
    "variants": [
        {
            "external_id": "gid://shopify/ProductVariant/201",
            "title": "Default Title",
            "available": True,
        }
    ],
}


def test_accepts_product_variant_gid() -> None:
    assert ShopifyConnectorAdapter.is_shopify_variant_id(
        "gid://shopify/ProductVariant/201"
    )


def test_resolves_single_variant_from_exact_product_title() -> None:
    variant_id, metadata = (
        ShopifyConnectorAdapter.resolve_variant_id_from_products(
            item_reference="EngagePilot Test T-Shirt",
            products=[SINGLE_VARIANT_PRODUCT],
        )
    )

    assert variant_id == "gid://shopify/ProductVariant/201"
    assert metadata["product"]["title"] == "EngagePilot Test T-Shirt"
    assert metadata["variant"]["title"] == "Default Title"


def test_rejects_ambiguous_product_matches() -> None:
    second_product = {
        **SINGLE_VARIANT_PRODUCT,
        "external_id": "gid://shopify/Product/102",
        "title": "Another T-Shirt",
        "handle": "another-t-shirt",
    }

    with pytest.raises(ConnectorInputError):
        ShopifyConnectorAdapter.resolve_variant_id_from_products(
            item_reference="T-Shirt",
            products=[SINGLE_VARIANT_PRODUCT, second_product],
        )


def test_requires_variant_selection_for_multi_variant_product() -> None:
    product = {
        **SINGLE_VARIANT_PRODUCT,
        "variants": [
            {
                "external_id": "gid://shopify/ProductVariant/301",
                "title": "Small",
                "available": True,
            },
            {
                "external_id": "gid://shopify/ProductVariant/302",
                "title": "Large",
                "available": True,
            },
        ],
    }

    with pytest.raises(ConnectorInputError):
        ShopifyConnectorAdapter.resolve_variant_id_from_products(
            item_reference="EngagePilot Test T-Shirt",
            products=[product],
        )
