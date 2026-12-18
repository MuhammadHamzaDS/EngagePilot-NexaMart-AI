from types import SimpleNamespace

import pytest

from app.connectors.django_commerce import (
    DjangoCommerceConnectorAdapter,
)
from app.connectors.exceptions import ConnectorRemoteError
from app.core.config import settings


def _connection(base_url: str = "http://192.168.1.20:8000"):
    return SimpleNamespace(base_url=base_url)


def _configure_local_checkout_environment(monkeypatch) -> None:
    monkeypatch.setattr(settings, "app_env", "development")
    monkeypatch.setattr(settings, "debug", True)
    monkeypatch.setattr(
        settings,
        "allow_insecure_connector_http",
        True,
    )
    monkeypatch.setattr(
        settings,
        "allow_private_connector_hosts",
        True,
    )


def test_https_checkout_is_allowed_without_local_dev_flags(monkeypatch):
    monkeypatch.setattr(settings, "app_env", "production")
    monkeypatch.setattr(settings, "debug", False)
    monkeypatch.setattr(
        settings,
        "allow_insecure_connector_http",
        False,
    )
    monkeypatch.setattr(
        settings,
        "allow_private_connector_hosts",
        False,
    )

    checkout_url = "https://store.example.com/checkout/session-123"

    result = DjangoCommerceConnectorAdapter.validate_checkout_handoff_url(
        checkout_url=checkout_url,
        connection=_connection("https://api.example.com"),
    )

    assert result == checkout_url


def test_localhost_http_checkout_is_allowed_only_in_explicit_local_dev(
    monkeypatch,
):
    _configure_local_checkout_environment(monkeypatch)

    checkout_url = "http://localhost:5173/checkout"

    result = DjangoCommerceConnectorAdapter.validate_checkout_handoff_url(
        checkout_url=checkout_url,
        connection=_connection(),
    )

    assert result == checkout_url


def test_localhost_http_checkout_is_rejected_in_production(monkeypatch):
    monkeypatch.setattr(settings, "app_env", "production")
    monkeypatch.setattr(settings, "debug", False)
    monkeypatch.setattr(
        settings,
        "allow_insecure_connector_http",
        False,
    )
    monkeypatch.setattr(
        settings,
        "allow_private_connector_hosts",
        False,
    )

    with pytest.raises(
        ConnectorRemoteError,
        match="unsafe checkout URL",
    ):
        DjangoCommerceConnectorAdapter.validate_checkout_handoff_url(
            checkout_url="http://localhost:5173/checkout",
            connection=_connection(),
        )


def test_non_loopback_http_checkout_is_rejected_even_in_local_dev(
    monkeypatch,
):
    _configure_local_checkout_environment(monkeypatch)

    with pytest.raises(
        ConnectorRemoteError,
        match="unsafe checkout URL",
    ):
        DjangoCommerceConnectorAdapter.validate_checkout_handoff_url(
            checkout_url="http://192.168.1.50:5173/checkout",
            connection=_connection(),
        )