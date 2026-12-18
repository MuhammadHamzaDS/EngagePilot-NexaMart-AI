from typing import Any, Literal

from pydantic import (
    BaseModel,
    Field,
    field_validator,
)

from app.agent_core.router_schema import (
    AgentLanguage,
    AgentRoute,
)


HistoryRole = Literal[
    "customer",
    "assistant",
    "owner",
    "system",
    "tool",
]

RequesterType = Literal[
    "customer",
    "owner",
    "agent",
]

WorkflowStatus = Literal[
    "general_response_required",
    "tool_execution_required",
    "rag_retrieval_required",
    "rag_and_tool_required",
    "clarification_required",
]


class AgentHistoryMessage(BaseModel):
    """Represent one recent message passed to the router."""

    role: HistoryRole

    content: str = Field(
        min_length=1,
        max_length=20000,
    )

    @field_validator(
        "content",
        mode="before",
    )
    @classmethod
    def normalize_content(
        cls,
        value: Any,
    ) -> Any:
        """Normalize history-message content."""

        if not isinstance(
            value,
            str,
        ):
            return value

        return value.strip()


class AgentRouterRequest(BaseModel):
    """
    Input used to route one conversation message.

    trusted_context must contain only backend-produced context.
    Raw customer-supplied metadata must never be copied into it.
    """

    latest_message: str = Field(
        min_length=1,
        max_length=20000,
    )

    history: list[
        AgentHistoryMessage
    ] = Field(
        default_factory=list,
        max_length=50,
    )

    available_capabilities: list[
        str
    ] = Field(
        default_factory=list,
        max_length=200,
    )

    requester_type: RequesterType = (
        "agent"
    )

    trusted_context: dict[
        str,
        Any,
    ] = Field(
        default_factory=dict,
    )

    @field_validator(
        "latest_message",
        mode="before",
    )
    @classmethod
    def normalize_latest_message(
        cls,
        value: Any,
    ) -> Any:
        """Normalize the latest message."""

        if not isinstance(
            value,
            str,
        ):
            return value

        return value.strip()

    @field_validator(
        "available_capabilities",
    )
    @classmethod
    def normalize_capabilities(
        cls,
        value: list[str],
    ) -> list[str]:
        """Normalize and deduplicate capability keys."""

        normalized_capabilities = {
            capability.strip().lower()
            for capability in value
            if isinstance(
                capability,
                str,
            )
            and capability.strip()
        }

        return sorted(
            normalized_capabilities
        )

    @field_validator(
        "trusted_context",
        mode="before",
    )
    @classmethod
    def validate_trusted_context(
        cls,
        value: Any,
    ) -> Any:
        """
        Ensure router workflow context has object shape.

        Trust is established by the service creating this payload,
        not by the client sending arbitrary metadata.
        """

        if value is None:
            return {}

        if not isinstance(
            value,
            dict,
        ):
            raise ValueError(
                "trusted_context must be an object."
            )

        return dict(
            value
        )


class AgentRouterResult(BaseModel):
    """Final validated result returned by the router."""

    route: AgentRoute
    workflow_status: WorkflowStatus

    capability_key: str | None
    arguments: dict[str, Any]

    normalized_user_request: str

    detected_language: AgentLanguage
    response_language: AgentLanguage

    clarification_question: str | None

    confidence: float
    decision_note: str