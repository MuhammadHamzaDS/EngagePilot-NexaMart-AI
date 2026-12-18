import asyncio
import ipaddress
import socket
from urllib.parse import urlparse

from app.connectors.exceptions import (
    UnsafeConnectorURLError,
)
from app.core.config import settings


async def validate_connector_url(
    url: str,
) -> str:
    """Validate an outbound connector URL against SSRF risks."""

    parsed_url = urlparse(url)

    if parsed_url.scheme not in {"http", "https"}:
        raise UnsafeConnectorURLError(
            "Connector URL must use HTTP or HTTPS."
        )

    if (
        parsed_url.scheme == "http"
        and not settings.allow_insecure_connector_http
    ):
        raise UnsafeConnectorURLError(
            "HTTP connector URLs are disabled. Use HTTPS."
        )

    hostname = parsed_url.hostname

    if hostname is None:
        raise UnsafeConnectorURLError(
            "Connector URL must include a valid hostname."
        )

    if parsed_url.username or parsed_url.password:
        raise UnsafeConnectorURLError(
            "Credentials must not be embedded in connector URLs."
        )

    try:
        address_info = await asyncio.to_thread(
            socket.getaddrinfo,
            hostname,
            parsed_url.port,
            type=socket.SOCK_STREAM,
        )
    except socket.gaierror as exc:
        raise UnsafeConnectorURLError(
            "Connector hostname could not be resolved."
        ) from exc

    resolved_addresses = {
        item[4][0]
        for item in address_info
    }

    for address in resolved_addresses:
        ip_address = ipaddress.ip_address(address)

        is_restricted = any(
            [
                ip_address.is_private,
                ip_address.is_loopback,
                ip_address.is_link_local,
                ip_address.is_multicast,
                ip_address.is_reserved,
                ip_address.is_unspecified,
            ]
        )

        if (
            is_restricted
            and not settings.allow_private_connector_hosts
        ):
            raise UnsafeConnectorURLError(
                "Connector URL resolves to a restricted network address."
            )

    normalized_url = url.rstrip("/")

    return normalized_url