from typing import Any, Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


AgentRoute = Literal[
    "general",
    "tool",
    "rag",
    "rag_and_tool",
    "clarification",
]

AgentLanguage = Literal[
    "en",
    "ur",
    "ur-Latn",
    "mixed",
    "unknown",
]

CAPABILITY_KEY_PATTERN = (
    r"^[a-z][a-z0-9_]*"
    r"(?:\.[a-z][a-z0-9_]*)+$"
)


class AgentRouteDecision(BaseModel):
    """Validated routing decision produced by the LLM."""

    route: AgentRoute

    capability_key: str | None = Field(
        default=None,
        min_length=3,
        max_length=150,
        pattern=CAPABILITY_KEY_PATTERN,
    )

    arguments: dict[str, Any] = Field(
        default_factory=dict,
    )

    normalized_user_request: str = Field(
        min_length=1,
        max_length=2000,
    )

    detected_language: AgentLanguage = "unknown"
    response_language: AgentLanguage = "en"

    clarification_question: str | None = Field(
        default=None,
        max_length=1000,
    )

    confidence: float = Field(
        ge=0.0,
        le=1.0,
    )

    decision_note: str = Field(
        min_length=1,
        max_length=500,
    )

    model_config = ConfigDict(
        extra="forbid",
    )

    @field_validator(
        "capability_key",
        mode="before",
    )
    @classmethod
    def normalize_capability_key(
        cls,
        value: Any,
    ) -> Any:
        """Normalize an optional capability key."""

        if not isinstance(value, str):
            return value

        normalized_value = value.strip().lower()

        return normalized_value or None

    @field_validator(
        "normalized_user_request",
        "clarification_question",
        "decision_note",
        mode="before",
    )
    @classmethod
    def normalize_text(
        cls,
        value: Any,
    ) -> Any:
        """Normalize generated text fields."""

        if not isinstance(value, str):
            return value

        normalized_value = " ".join(value.split())

        return normalized_value or None

    @model_validator(mode="after")
    def validate_route_requirements(
        self,
    ) -> Self:
        """Validate the fields required by the selected route."""

        routes_requiring_capability = {
            "tool",
            "rag_and_tool",
        }

        if (
            self.route in routes_requiring_capability
            and self.capability_key is None
        ):
            raise ValueError(
                f"Route '{self.route}' requires capability_key."
            )

        if (
            self.route not in routes_requiring_capability
            and self.capability_key is not None
        ):
            raise ValueError(
                f"Route '{self.route}' must not include "
                "capability_key."
            )

        if (
            self.route == "clarification"
            and not self.clarification_question
        ):
            raise ValueError(
                "Clarification route requires "
                "clarification_question."
            )

        if self.route != "clarification":
            self.clarification_question = None

        if self.route not in routes_requiring_capability:
            self.arguments = {}

        return self