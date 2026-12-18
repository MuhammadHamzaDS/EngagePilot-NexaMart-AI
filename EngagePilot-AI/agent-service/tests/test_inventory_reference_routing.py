from app.agent_core.nodes import resolve_inventory_item_reference


def test_resolves_roman_urdu_product_title() -> None:
    reference = resolve_inventory_item_reference(
        latest_message=(
            "EngagePilot Test T-Shirt ka stock check karo."
        ),
        normalized_user_request=(
            "check stock for EngagePilot Test T-Shirt"
        ),
        arguments={},
        history=[],
    )

    assert reference == "EngagePilot Test T-Shirt"


def test_keeps_existing_variant_gid() -> None:
    reference = resolve_inventory_item_reference(
        latest_message="Stock check karo.",
        normalized_user_request="check stock",
        arguments={
            "item_id": "gid://shopify/ProductVariant/201",
        },
        history=[],
    )

    assert reference == "gid://shopify/ProductVariant/201"


def test_resolves_pronoun_from_recent_product_result() -> None:
    reference = resolve_inventory_item_reference(
        latest_message="Iska stock check karo.",
        normalized_user_request="check its stock",
        arguments={},
        history=[
            {
                "role": "assistant",
                "content": (
                    "**EngagePilot Test T-Shirt**\n"
                    "Price: PKR 2,500"
                ),
            }
        ],
    )

    assert reference == "EngagePilot Test T-Shirt"


def test_does_not_invent_reference_when_missing() -> None:
    reference = resolve_inventory_item_reference(
        latest_message="Stock check karo.",
        normalized_user_request="check stock",
        arguments={},
        history=[],
    )

    assert reference is None


def test_available_products_listing_is_not_inventory_intent() -> None:
    from types import SimpleNamespace

    from app.agent_core.nodes import _is_inventory_intent

    decision = SimpleNamespace(
        capability_key="products.search",
    )

    assert (
        _is_inventory_intent(
            latest_message=(
                "Mujhe store ke available products dikhao."
            ),
            normalized_user_request=(
                "Show available products in the store"
            ),
            decision=decision,
        )
        is False
    )


def test_pronoun_after_multiple_products_requires_clarification() -> None:
    reference = resolve_inventory_item_reference(
        latest_message="Iska stock check karo.",
        normalized_user_request="check its stock",
        arguments={},
        history=[
            {
                "role": "assistant",
                "content": (
                    "**Product One**\nPrice: 100\n\n"
                    "**Product Two**\nPrice: 200"
                ),
            }
        ],
    )

    assert reference is None
