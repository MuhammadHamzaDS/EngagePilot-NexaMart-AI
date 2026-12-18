from app.agent_core.graph import (
    agent_router_graph,
)
from app.core.config import settings
from app.schemas.agent_router import (
    AgentRouterRequest,
    AgentRouterResult,
)


class AgentRouterError(RuntimeError):
    """Raised when the agent router cannot process a message."""


class AgentRouterService:
    """Route messages through Groq Qwen and LangGraph."""

    async def route_message(
        self,
        payload: AgentRouterRequest,
    ) -> AgentRouterResult:
        """Route one message and return a validated result."""

        history_limit = max(
            1,
            settings.agent_max_history_messages,
        )

        recent_history = payload.history[
            -history_limit:
        ]

        initial_state = {
            "latest_message": (
                payload.latest_message
            ),
            "history": [
                message.model_dump()
                for message in recent_history
            ],
            "available_capabilities": (
                payload.available_capabilities
            ),
            "requester_type": (
                payload.requester_type
            ),
            "trusted_context": dict(
                payload.trusted_context
            ),
        }

        try:
            result = await agent_router_graph.ainvoke(
                initial_state
            )

        except Exception as exc:
            raise AgentRouterError(
                "The Groq Qwen router could not "
                "process the message."
            ) from exc

        try:
            return AgentRouterResult(
                route=result["route"],
                workflow_status=result[
                    "workflow_status"
                ],
                capability_key=result.get(
                    "capability_key"
                ),
                arguments=result.get(
                    "arguments",
                    {},
                ),
                normalized_user_request=result[
                    "normalized_user_request"
                ],
                detected_language=result[
                    "detected_language"
                ],
                response_language=result[
                    "response_language"
                ],
                clarification_question=result.get(
                    "clarification_question"
                ),
                confidence=result[
                    "confidence"
                ],
                decision_note=result[
                    "decision_note"
                ],
            )

        except (
            KeyError,
            TypeError,
            ValueError,
        ) as exc:
            raise AgentRouterError(
                "The agent router returned "
                "an invalid result."
            ) from exc


agent_router_service = (
    AgentRouterService()
)