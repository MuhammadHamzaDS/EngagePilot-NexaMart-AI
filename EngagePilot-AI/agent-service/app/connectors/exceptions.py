class ConnectorAdapterError(Exception):
    """Base error raised by connector adapters."""


class ConnectorConfigurationError(
    ConnectorAdapterError
):
    """Raised when connector configuration is invalid."""


class ConnectorAuthenticationError(
    ConnectorAdapterError
):
    """Raised when a remote system rejects credentials."""


class ConnectorNetworkError(
    ConnectorAdapterError
):
    """Raised when a remote system cannot be reached."""


class ConnectorRemoteError(
    ConnectorAdapterError
):
    """Raised when a remote system returns an error."""


class ConnectorInputError(
    ConnectorAdapterError
):
    """Raised when connector action input is invalid."""


class ConnectorCapabilityNotSupportedError(
    ConnectorAdapterError
):
    """Raised when a connector does not implement a capability."""


class UnsafeConnectorURLError(
    ConnectorConfigurationError
):
    """Raised when an outbound connector URL is unsafe."""