class AgentRouterModelOutputError(RuntimeError):
    """Raised when the LLM repeatedly returns invalid router output."""


class AgentResponseGenerationError(RuntimeError):
    """Raised when the LLM cannot generate a valid response."""