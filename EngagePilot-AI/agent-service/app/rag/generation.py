from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage

from app.agent_core.parsing import extract_message_text
from app.llm import get_chat_model
from app.rag.exceptions import RAGGenerationError
from app.rag.prompts import (
    RAG_AND_TOOL_RESPONSE_SYSTEM_PROMPT,
    RAG_RESPONSE_SYSTEM_PROMPT,
    build_rag_and_tool_response_prompt,
    build_rag_response_prompt,
)
from app.rag.retrieval import RetrievedKnowledgeChunk


MAXIMUM_RAG_RESPONSE_LENGTH = 20000


async def _generate_grounded_response(
    *,
    system_prompt: str,
    user_prompt: str,
) -> str:
    """Generate and validate one grounded customer response."""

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
        raise RAGGenerationError(
            "The language model could not generate "
            "a grounded response."
        ) from exc

    if not response_text:
        raise RAGGenerationError(
            "The language model returned an empty "
            "grounded response."
        )

    if len(response_text) > MAXIMUM_RAG_RESPONSE_LENGTH:
        raise RAGGenerationError(
            "The grounded response exceeded "
            "the maximum allowed length."
        )

    return response_text


async def generate_rag_answer(
    *,
    latest_message: str,
    history: list[dict[str, str]],
    response_language: str,
    matches: list[RetrievedKnowledgeChunk],
) -> str:
    """Generate a response grounded in retrieved knowledge."""

    if not matches:
        raise RAGGenerationError(
            "A RAG answer requires at least one "
            "retrieved knowledge chunk."
        )

    return await _generate_grounded_response(
        system_prompt=RAG_RESPONSE_SYSTEM_PROMPT,
        user_prompt=build_rag_response_prompt(
            latest_message=latest_message,
            history=history,
            response_language=response_language,
            matches=matches,
        ),
    )


async def generate_rag_and_tool_answer(
    *,
    latest_message: str,
    history: list[dict[str, str]],
    response_language: str,
    capability_key: str,
    tool_output: dict[str, Any],
    matches: list[RetrievedKnowledgeChunk],
) -> str:
    """Generate one response from tool data and RAG context."""

    if not matches:
        raise RAGGenerationError(
            "A combined RAG response requires at least "
            "one retrieved knowledge chunk."
        )

    return await _generate_grounded_response(
        system_prompt=RAG_AND_TOOL_RESPONSE_SYSTEM_PROMPT,
        user_prompt=build_rag_and_tool_response_prompt(
            latest_message=latest_message,
            history=history,
            response_language=response_language,
            capability_key=capability_key,
            tool_output=tool_output,
            matches=matches,
        ),
    )
