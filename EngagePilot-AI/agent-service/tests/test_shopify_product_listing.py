from app.connectors.shopify import ShopifyConnectorAdapter


def test_generic_catalog_queries_are_detected() -> None:
    queries = [
        "available products",
        "all products",
        "show me all available products",
        "store catalogue",
    ]

    for query in queries:
        assert ShopifyConnectorAdapter.is_generic_product_listing_query(
            query
        )


def test_specific_product_queries_remain_searches() -> None:
    queries = [
        "EngagePilot Test T-Shirt",
        "available t-shirts",
        "Nike shoes",
    ]

    for query in queries:
        assert not ShopifyConnectorAdapter.is_generic_product_listing_query(
            query
        )


def test_listing_query_builds_safe_filters() -> None:
    query = ShopifyConnectorAdapter.build_product_listing_query(
        {
            "available_only": True,
            "min_price": 1000,
            "max_price": 3000,
            "vendor": 'Demo "Vendor"',
            "product_type": "T Shirt",
            "tag": "featured",
        }
    )

    assert query is not None
    assert "available_for_sale:true" in query
    assert "variants.price:>=1000" in query
    assert "variants.price:<=3000" in query
    assert 'vendor:"Demo \"Vendor\""' in query
    assert 'product_type:"T Shirt"' in query
    assert 'tag:"featured"' in query
