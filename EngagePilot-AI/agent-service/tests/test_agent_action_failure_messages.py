from app.services.agent_response import AgentResponseService


def test_multiple_variants_becomes_customer_clarification() -> None:
    message, can_correct, code = (
        AgentResponseService._build_action_failure_message(
            language="ur-Latn",
            capability_key="inventory.check",
            error_message=(
                "This Shopify product has multiple variants."
            ),
        )
    )

    assert can_correct is True
    assert code == "variant_selection_required"
    assert "size" in message.casefold()


def test_remote_failure_remains_generic() -> None:
    message, can_correct, code = (
        AgentResponseService._build_action_failure_message(
            language="en",
            capability_key="inventory.check",
            error_message="Shopify Storefront API could not be reached.",
        )
    )

    assert can_correct is False
    assert code == "action_failed"
    assert "could not" in message.casefold()
