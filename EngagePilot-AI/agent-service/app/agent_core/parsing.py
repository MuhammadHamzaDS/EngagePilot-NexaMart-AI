import json
import re
from typing import Any


_REASONING_BLOCK_PATTERN = re.compile(
    r"<(?:think|analysis|reasoning)(?:\s[^>]*)?>"
    r".*?"
    r"</(?:think|analysis|reasoning)\s*>",
    flags=re.IGNORECASE | re.DOTALL,
)

_REASONING_TAG_PATTERN = re.compile(
    r"</?(?:think|analysis|reasoning)(?:\s[^>]*)?>",
    flags=re.IGNORECASE,
)



def remove_hidden_reasoning(
    value: str,
) -> str:
    """Remove accidental model reasoning blocks from visible output."""

    cleaned_value = value.strip()

    while _REASONING_BLOCK_PATTERN.search(cleaned_value):
        cleaned_value = _REASONING_BLOCK_PATTERN.sub(
            "",
            cleaned_value,
        ).strip()

    # Never expose a partially generated reasoning block. An unmatched
    # opening tag means the provider did not return a safe final answer.
    if re.search(
        r"<(?:think|analysis|reasoning)(?:\s[^>]*)?>",
        cleaned_value,
        flags=re.IGNORECASE,
    ):
        raise ValueError(
            "The model returned an incomplete reasoning block."
        )

    cleaned_value = _REASONING_TAG_PATTERN.sub(
        "",
        cleaned_value,
    ).strip()

    return cleaned_value



def extract_message_text(
    response: Any,
) -> str:
    """Extract safe textual content from a LangChain response."""

    content = getattr(
        response,
        "content",
        response,
    )

    if isinstance(content, str):
        normalized_content = remove_hidden_reasoning(
            content
        )

        if not normalized_content:
            raise ValueError(
                "The model returned an empty response."
            )

        return normalized_content

    if isinstance(content, list):
        text_parts: list[str] = []

        for part in content:
            if isinstance(part, str):
                text_parts.append(part)
                continue

            if isinstance(part, dict):
                text_value = part.get("text")

                if isinstance(text_value, str):
                    text_parts.append(text_value)

        combined_text = remove_hidden_reasoning(
            "\n".join(text_parts)
        )

        if combined_text:
            return combined_text

    raise ValueError(
        "The model response did not contain safe text."
    )



def remove_json_code_fence(
    value: str,
) -> str:
    """Remove accidental Markdown JSON fences."""

    stripped_value = value.strip()

    if stripped_value.startswith("```json"):
        stripped_value = stripped_value[7:]

    elif stripped_value.startswith("```"):
        stripped_value = stripped_value[3:]

    if stripped_value.endswith("```"):
        stripped_value = stripped_value[:-3]

    return stripped_value.strip()



def parse_json_object(
    value: str,
) -> dict[str, Any]:
    """Parse model text as one JSON object."""

    normalized_value = remove_json_code_fence(
        remove_hidden_reasoning(value)
    )

    parsed_value = json.loads(
        normalized_value
    )

    if not isinstance(parsed_value, dict):
        raise ValueError(
            "The model output must be a JSON object."
        )

    return parsed_value
