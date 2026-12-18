"""Agent-level tests; run after installing requirements and providing test env."""
import asyncio
from types import SimpleNamespace

import pytest

from app.capabilities import capability_handler_registry
from app.capabilities.customer_actions import CUSTOMER_ACTION_SPECS, CustomerActionHandler
from app.capabilities.exceptions import CapabilityHandlerInputError
from app.connectors.django_commerce import DjangoCommerceConnectorAdapter


def test_all_actions_have_unique_registry_keys_and_readable_policy():
    assert len(CUSTOMER_ACTION_SPECS) == 20
    keys = [spec.key for spec in CUSTOMER_ACTION_SPECS]
    assert len(keys) == len(set(keys))
    for spec in CUSTOMER_ACTION_SPECS:
        assert capability_handler_registry.get(spec.implementation_key)
        if spec.action_type == "write" and spec.risk_level == "high":
            assert spec.execution_mode == "customer_confirmation"


def test_handler_rejects_untrusted_identity():
    handler = CustomerActionHandler(CUSTOMER_ACTION_SPECS[0])
    with pytest.raises(CapabilityHandlerInputError):
        asyncio.run(handler.execute(
            connector_adapter=DjangoCommerceConnectorAdapter(),
            connection=SimpleNamespace(id="test", base_url="http://localhost"),
            credentials={"api_token": "test"}, input_payload={"verified_customer_id": "other"},
            policy_settings={}, connector_configuration={},
        ))


def test_connector_passes_fixed_action_and_verified_identity(monkeypatch):
    adapter = DjangoCommerceConnectorAdapter()
    recorded = {}

    async def build_remote_url(**kwargs):
        return "https://example.test/api/integrations/engagepilot/capabilities/customer/action/"

    async def request(**kwargs):
        recorded.update(kwargs)
        return {"message": "Wishlist retrieved", "items": []}

    monkeypatch.setattr(adapter, "build_remote_url", build_remote_url)
    monkeypatch.setattr(adapter, "perform_json_request", request)
    result = asyncio.run(adapter.execute_customer_action(
        connection=SimpleNamespace(id="fake-connection"),
        credentials={"api_token": "test-token"},
        input_payload={"action": "wishlist.list", "verified_customer_id": "customer:15", "arguments": {}},
        connector_configuration={},
    ))
    assert recorded["json_payload"]["verified_customer_id"] == "customer:15"
    assert recorded["json_payload"]["action"] == "wishlist.list"
    assert "test-token" in recorded["headers"]["Authorization"]
    assert result.output_payload["items"] == []
