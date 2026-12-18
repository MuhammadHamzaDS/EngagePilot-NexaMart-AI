from typing import Any

from langchain_core.messages import (
    HumanMessage,
    SystemMessage,
)

from app.agent_core.exceptions import (
    AgentResponseGenerationError,
)
from app.agent_core.parsing import extract_message_text
from app.agent_core.response_prompts import (
    GENERAL_RESPONSE_SYSTEM_PROMPT,
    TOOL_RESPONSE_SYSTEM_PROMPT,
    build_general_response_prompt,
    build_tool_response_prompt,
)
from app.llm import get_chat_model


MAXIMUM_RESPONSE_LENGTH = 20000


async def _generate_text_response(
    *,
    system_prompt: str,
    user_prompt: str,
) -> str:
    """Generate and validate one customer-facing response."""

    chat_model = get_chat_model()

    try:
        response = await chat_model.ainvoke(
            [
                SystemMessage(
                    content=system_prompt,
                ),
                HumanMessage(
                    content=user_prompt,
                ),
            ]
        )

        response_text = extract_message_text(
            response
        ).strip()

    except Exception as exc:
        raise AgentResponseGenerationError(
            "The language model could not generate a response."
        ) from exc

    if not response_text:
        raise AgentResponseGenerationError(
            "The language model returned an empty response."
        )

    if len(response_text) > MAXIMUM_RESPONSE_LENGTH:
        raise AgentResponseGenerationError(
            "The generated response exceeded "
            "the maximum allowed length."
        )

    return response_text


async def generate_general_response(
    *,
    latest_message: str,
    history: list[dict[str, str]],
    response_language: str,
) -> str:
    """Generate a general customer-facing reply."""

    return await _generate_text_response(
        system_prompt=GENERAL_RESPONSE_SYSTEM_PROMPT,
        user_prompt=build_general_response_prompt(
            latest_message=latest_message,
            history=history,
            response_language=response_language,
        ),
    )


async def generate_tool_response(
    *,
    latest_message: str,
    history: list[dict[str, str]],
    response_language: str,
    capability_key: str,
    tool_output: dict[str, Any],
) -> str:
    """Generate a response from a successful tool result."""

    return await _generate_text_response(
        system_prompt=TOOL_RESPONSE_SYSTEM_PROMPT,
        user_prompt=build_tool_response_prompt(
            latest_message=latest_message,
            history=history,
            response_language=response_language,
            capability_key=capability_key,
            tool_output=tool_output,
        ),
    )