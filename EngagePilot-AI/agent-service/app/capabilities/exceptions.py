class CapabilityHandlerError(Exception):
    """Base error raised by capability handlers."""


class CapabilityHandlerConfigurationError(
    CapabilityHandlerError
):
    """Raised when handler configuration is invalid."""


class CapabilityHandlerAuthenticationError(
    CapabilityHandlerError
):
    """Raised when a remote system rejects credentials."""


class CapabilityHandlerNetworkError(
    CapabilityHandlerError
):
    """Raised when a remote system cannot be reached."""


class CapabilityHandlerRemoteError(
    CapabilityHandlerError
):
    """Raised when a remote capability returns an error."""


class CapabilityHandlerInputError(
    CapabilityHandlerError
):
    """Raised when capability input is invalid."""