class LLMConfigurationError(RuntimeError):
    """Raised when an LLM provider is not configured correctly."""


class UnsupportedLLMProviderError(RuntimeError):
    """Raised when an unsupported LLM provider is selected."""