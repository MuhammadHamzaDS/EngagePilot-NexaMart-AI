from typing import Any, TypedDict


class AgentState(TypedDict, total=False):
    """
    State passed between EngagePilot LangGraph nodes.

    trusted_context contains backend-produced workflow context.
    It must never contain raw secrets or trust arbitrary
    customer-supplied identifiers.
    """

    latest_message: str

    history: list[dict[str, str]]

    available_capabilities: list[str]

    # Trusted actor type supplied by the backend.
    requester_type: str

    # Backend-produced conversational workflow context.
    #
    # Example:
    #
    # {
    #     "order_cancel_context": {
    #         "candidate_count": 2,
    #         "orders": [...]
    #     }
    # }
    #
    # This is NOT message_metadata supplied by the customer.
    trusted_context: dict[str, Any]

    route: str

    capability_key: str | None

    arguments: dict[str, Any]

    normalized_user_request: str

    detected_language: str
    response_language: str

    clarification_question: str | None

    confidence: float
    decision_note: str

    workflow_status: str