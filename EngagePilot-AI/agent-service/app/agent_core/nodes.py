import json
import re
from typing import Any, Literal

from langchain_core.messages import (
    HumanMessage,
    SystemMessage,
)

from app.agent_core.exceptions import (
    AgentRouterModelOutputError,
)
from app.agent_core.parsing import (
    extract_message_text,
    parse_json_object,
)
from app.agent_core.prompts import (
    AGENT_ROUTER_SYSTEM_PROMPT,
    build_router_user_prompt,
)
from app.agent_core.router_schema import (
    AgentRouteDecision,
)
from app.agent_core.state import AgentState
from app.core.config import settings
from app.llm import get_json_chat_model


def build_unavailable_action_question(
    language: str,
) -> str:
    """Return a language-appropriate unavailable-action message."""

    if language == "ur-Latn":
        return (
            "Ye action is connected store ke liye "
            "abhi available nahi hai."
        )

    if language == "ur":
        return (
            "یہ کارروائی اس منسلک اسٹور کے لیے "
            "ابھی دستیاب نہیں ہے۔"
        )

    if language == "mixed":
        return (
            "Ye action connected store ke liye "
            "currently available nahi hai."
        )

    return (
        "This action is not currently available "
        "for the connected store."
    )


def normalize_human_text(
    value: str,
) -> str:
    """Normalize human-readable text."""

    return " ".join(
        value.strip().split()
    )


def clean_product_query(
    value: str,
) -> str:
    """Clean harmless command text from a product query."""

    product_query = normalize_human_text(
        value
    )

    product_query = re.sub(
        r"^(?:please\s+|kindly\s+)",
        "",
        product_query,
        flags=re.IGNORECASE,
    )

    product_query = product_query.strip(
        " ,.:;-"
    )

    return normalize_human_text(
        product_query
    )


def normalize_common_command_typos(
    value: str,
) -> str:
    """Normalize a few common harmless chat typos."""

    normalized = normalize_human_text(
        value
    )

    replacements = (
        (
            r"\baailable\b",
            "available",
        ),
        (
            r"\bavailble\b",
            "available",
        ),
        (
            r"\bstocke\b",
            "stock",
        ),
    )

    for pattern, replacement in replacements:
        normalized = re.sub(
            pattern,
            replacement,
            normalized,
            flags=re.IGNORECASE,
        )

    return normalize_human_text(
        normalized
    )


def is_meaningful_product_query(
    value: str,
) -> bool:
    """
    Return True when text contains a meaningful product reference.

    Generic references such as "this product" must not be guessed.
    """

    normalized_value = (
        normalize_human_text(
            value
        )
        .casefold()
    )

    ambiguous_values = {
        "product",
        "the product",
        "this product",
        "this item",
        "item",
        "is product",
        "iss product",
        "ye product",
        "ye item",
        "this",
        "it",
        "isko",
        "is ko",
        "usko",
        "us ko",
    }

    if normalized_value in ambiguous_values:
        return False

    return len(
        normalized_value
    ) >= 3


def detect_simple_language(
    text: str,
) -> str:
    """
    Detect enough language information for deterministic routes.

    The normal LLM router still performs richer language detection
    for requests that are not pre-routed.
    """

    if re.search(
        r"[\u0600-\u06FF]",
        text,
    ):
        return "ur"

    normalized_text = (
        f" {text.casefold()} "
    )

    roman_urdu_markers = (
        " ka ",
        " ki ",
        " ke ",
        " mera ",
        " meri ",
        " mere ",
        " wala ",
        " wali ",
        " haan ",
        " han ",
        " ji ",
        " jee ",
        " konsa ",
        " konsi ",
        " konsy ",
        " konse ",
        " kon se ",
        " kaun se ",
        " kya ",
        " kitna ",
        " kitni ",
        " kitne ",
        " hai ",
        " hain ",
        " hy ",
        " dikhao",
        " dikhado",
        " batao",
        " btao",
        " kar do",
        " kardo",
        " kr do",
        " kar dein",
        " kar den",
        " karo",
        " krdo",
    )

    if any(
        marker in normalized_text
        for marker in roman_urdu_markers
    ):
        return "ur-Latn"

    return "en"



def has_product_catalog_list_intent(
    text: str,
) -> bool:
    """Return True for a generic product/catalog listing request."""

    if not isinstance(
        text,
        str,
    ):
        return False

    normalized = normalize_common_command_typos(
        text
    ).casefold()

    normalized = re.sub(
        r"[^a-z0-9\s]+",
        " ",
        normalized,
    )

    normalized = " ".join(
        normalized.split()
    )

    patterns = (
        r"\b(?:what|which)\s+products?\s+(?:are\s+)?(?:currently\s+)?available\b",
        r"\bwhat\s+products?\s+do\s+(?:you|we)\s+have\b",
        r"\b(?:show|list)\s+(?:me\s+)?(?:all\s+)?(?:available\s+)?products?\b",
        r"\b(?:show|list)\s+(?:the\s+)?(?:product\s+)?catalog(?:ue)?\b",
        r"\b(?:konsy|konse|konsa|konsi)\s+products?\s+(?:available\s+)?(?:hai|hain|hy|ha)?\b",
        r"\bkaun\s+se\s+products?\s+(?:available\s+)?(?:hai|hain|hy|ha)?\b",
        r"\bkya\s+kya\s+products?\s+(?:available\s+)?(?:hai|hain|hy|ha)?\b",
        r"\b(?:available\s+)?products?\s+(?:dikhao|dikhado|batao|btao)\b",
        r"\bproducts?\s+(?:show|list)\s+(?:karo|kar\s+do|kr\s+do|kardo|krdo)\b",
    )

    return any(
        re.search(
            pattern,
            normalized,
            flags=re.IGNORECASE,
        )
        is not None
        for pattern in patterns
    )


def build_pre_routed_product_catalog_list(
    *,
    state: AgentState,
    available_capabilities: set[str],
) -> dict[str, Any] | None:
    """Pre-route a generic product/catalog listing request."""

    if (
        "products.search"
        not in available_capabilities
    ):
        return None

    latest_message = state.get(
        "latest_message",
        "",
    )

    if not isinstance(
        latest_message,
        str,
    ):
        return None

    if not has_product_catalog_list_intent(
        latest_message
    ):
        return None

    detected_language = detect_simple_language(
        latest_message
    )

    normalized_query = normalize_common_command_typos(
        latest_message
    )

    return {
        "route": "tool",
        "capability_key": "products.search",
        "arguments": {
            "query": normalized_query,
            "limit": 10,
            "cursor": None,
            "available_only": True,
            "min_price": None,
            "max_price": None,
            "vendor": None,
            "product_type": None,
            "tag": None,
        },
        "normalized_user_request": (
            "List currently available products"
        ),
        "detected_language": detected_language,
        "response_language": detected_language,
        "clarification_question": None,
        "confidence": 1.0,
        "decision_note": (
            "A generic product catalog listing request was "
            "deterministically identified. The connected store "
            "will return currently available products."
        ),
    }


def extract_inventory_check_arguments(
    *,
    latest_message: str,
    normalized_user_request: str = "",
) -> dict[str, Any] | None:
    """
    Extract an explicit live inventory-check request deterministically.

    The router keeps the human product reference only. A trusted product or
    variant identifier is resolved later from the connected store by the
    capability argument resolver.
    """

    candidate_messages = [
        normalized_user_request,
        latest_message,
    ]

    patterns = [
        re.compile(
            r"""
            \bhow\s+many\s+
            (?P<product>.+?)
            \s+
            (?:
                are\s+
                |is\s+
            )?
            (?:
                currently\s+
            )?
            (?:
                in\s+stock
                |available
            )
            \b
            """,
            flags=(
                re.IGNORECASE
                | re.VERBOSE
            ),
        ),
        re.compile(
            r"""
            \b(?:
                check
                |show
                |tell\s+me
            )
            \s+
            (?:the\s+)?
            (?:
                stock
                |inventory
                |availability
            )
            \s+
            (?:for|of)\s+
            (?P<product>.+?)
            \s*$
            """,
            flags=(
                re.IGNORECASE
                | re.VERBOSE
            ),
        ),
        re.compile(
            r"""
            \b(?:is|are)\s+
            (?P<product>.+?)
            \s+
            (?:
                in\s+stock
                |available
            )
            \b
            """,
            flags=(
                re.IGNORECASE
                | re.VERBOSE
            ),
        ),
        re.compile(
            r"""
            \bdo\s+(?:you|we)\s+have\s+
            (?P<product>.+?)
            \s+
            (?:
                in\s+stock
                |available
            )
            \b
            """,
            flags=(
                re.IGNORECASE
                | re.VERBOSE
            ),
        ),
        re.compile(
            r"""
            (?P<product>.+?)
            \s+(?:ka|ki|ke)\s+
            (?:current\s+)?
            (?:stock|inventory)
            \s+
            (?:kitna|kitni|kitne|kya)
            (?:\s+available)?
            (?:\s+(?:hai|hain|hy|ha))?
            \b
            """,
            flags=(
                re.IGNORECASE
                | re.VERBOSE
            ),
        ),
        re.compile(
            r"""
            (?P<product>.+?)
            \s+(?:ka|ki|ke)\s+
            (?:kitna|kitni|kitne)
            \s+
            (?:stock|inventory)
            (?:\s+available)?
            (?:\s+(?:hai|hain|hy|ha))?
            \b
            """,
            flags=(
                re.IGNORECASE
                | re.VERBOSE
            ),
        ),
        re.compile(
            r"""
            (?P<product>.+?)
            \s+(?:ka|ki|ke)\s+
            (?:current\s+)?
            (?:stock|inventory)
            \s+
            available
            (?:\s+(?:hai|hain|hy|ha))?
            \b
            """,
            flags=(
                re.IGNORECASE
                | re.VERBOSE
            ),
        ),
        re.compile(
            r"""
            (?P<product>.+?)
            \s+(?:ka|ki|ke)\s+
            (?:stock|inventory)
            \s+
            (?:kitna|kitni|kitne)
            \b
            """,
            flags=(
                re.IGNORECASE
                | re.VERBOSE
            ),
        ),
        re.compile(
            r"""
            \b(?:
                stock
                |inventory
                |availability
            )
            \s+
            (?:for|of)\s+
            (?P<product>.+?)
            \s*$
            """,
            flags=(
                re.IGNORECASE
                | re.VERBOSE
            ),
        ),
    ]

    for candidate_message in candidate_messages:
        if not isinstance(
            candidate_message,
            str,
        ):
            continue

        normalized_candidate = normalize_common_command_typos(
            candidate_message
        )

        if not normalized_candidate:
            continue

        for pattern in patterns:
            match = pattern.search(
                normalized_candidate
            )

            if match is None:
                continue

            product_query = clean_product_query(
                match.group(
                    "product"
                )
            )

            if not is_meaningful_product_query(
                product_query
            ):
                continue

            variant_query = None

            trailing_text = normalized_candidate[
                match.end(): 
            ].strip(" ?.!")

            combined_query = product_query

            if trailing_text:
                combined_query += " " + trailing_text

            variant_match = re.search(
                r"\s+(?:in|with)\s+"
                r"(?P<variant>"
                r"(?:size|colou?r|storage|ram|capacity)\s+.+"
                r"|\d+\s*(?:gb|tb|mb)(?:\s+ram)?"
                r"|.+?\s+colou?r(?:\s+size\s+.+)?"
                r")\s*$",
                combined_query,
                flags=re.IGNORECASE,
            )

            if variant_match:
                candidate_product = clean_product_query(
                    combined_query[:variant_match.start()]
                )

                candidate_variant = variant_match.group(
                    "variant"
                ).strip(" ?.!")

                candidate_variant = re.sub(
                    r"\b(?:size|colou?r|storage|capacity)\b",
                    " ",
                    candidate_variant,
                    flags=re.IGNORECASE,
                )

                candidate_variant = " ".join(
                    candidate_variant.split()
                )

                if (
                    candidate_variant
                    and is_meaningful_product_query(candidate_product)
                ):
                    product_query = candidate_product
                    variant_query = candidate_variant

            return {
                "item_id": None,
                "product_query": product_query,
                "variant_query": variant_query,
                "requested_quantity": 1,
                "location_id": None,
            }

    return None


def build_pre_routed_inventory_check(
    *,
    state: AgentState,
    available_capabilities: set[str],
) -> dict[str, Any] | None:
    """Pre-route an explicit live inventory check before LLM routing."""

    if (
        "inventory.check"
        not in available_capabilities
    ):
        return None

    latest_message = state.get(
        "latest_message",
        "",
    )

    if not isinstance(
        latest_message,
        str,
    ):
        return None

    arguments = extract_inventory_check_arguments(
        latest_message=latest_message,
    )

    if arguments is None:
        return None

    product_query = arguments[
        "product_query"
    ]

    detected_language = detect_simple_language(
        latest_message
    )

    return {
        "route": "tool",
        "capability_key": "inventory.check",
        "arguments": arguments,
        "normalized_user_request": (
            f"Check stock for {product_query}"
        ),
        "detected_language": detected_language,
        "response_language": detected_language,
        "clarification_question": None,
        "confidence": 1.0,
        "decision_note": (
            "An explicit live inventory check was deterministically "
            "identified from a human product reference. The connected "
            "store will resolve the trusted product or variant identifier."
        ),
    }


def extract_inventory_update_arguments(
    *,
    latest_message: str,
    normalized_user_request: str = "",
) -> dict[str, Any] | None:
    """
    Extract an explicit inventory-update request deterministically.

    This does not resolve or invent platform identifiers.
    Product/variant IDs are resolved later through trusted
    connector data.
    """

    candidate_messages = [
        normalized_user_request,
        latest_message,
    ]

    patterns = [
        re.compile(
            r"""
            \bset\s+
            (?:the\s+)?
            (?:stock|inventory|quantity)\s+
            (?:of\s+)?
            (?P<product>.+?)
            \s+(?:to|=)\s*
            (?P<quantity>\d+)
            \b
            """,
            flags=(
                re.IGNORECASE
                | re.VERBOSE
            ),
        ),
        re.compile(
            r"""
            \b(?:set|change|update)\s+
            (?P<product>.+?)
            \s+
            (?:stock|inventory|quantity)
            \s+(?:to|=)\s*
            (?P<quantity>\d+)
            \b
            """,
            flags=(
                re.IGNORECASE
                | re.VERBOSE
            ),
        ),
        re.compile(
            r"""
            \b(?:stock|inventory|quantity)\s+
            (?:of\s+)?
            (?P<product>.+?)
            \s+(?:to|=)\s*
            (?P<quantity>\d+)
            \b
            """,
            flags=(
                re.IGNORECASE
                | re.VERBOSE
            ),
        ),
        re.compile(
            r"""
            (?P<product>.+?)
            \s+(?:ka|ki|ke)\s+
            (?:stock|inventory|quantity)
            \s+
            (?P<quantity>\d+)
            (?:
                \s+
                (?:
                    kar\s*do
                    |kardo
                    |kr\s*do
                    |krdo
                    |kar\s*dein
                    |kar\s*den
                    |karo
                )
            )?
            \b
            """,
            flags=(
                re.IGNORECASE
                | re.VERBOSE
            ),
        ),
    ]

    for candidate_message in candidate_messages:
        if not isinstance(
            candidate_message,
            str,
        ):
            continue

        normalized_candidate = (
            normalize_human_text(
                candidate_message
            )
        )

        if not normalized_candidate:
            continue

        for pattern in patterns:
            match = pattern.search(
                normalized_candidate
            )

            if match is None:
                continue

            product_query = (
                clean_product_query(
                    match.group(
                        "product"
                    )
                )
            )

            if not is_meaningful_product_query(
                product_query
            ):
                continue

            try:
                quantity = int(
                    match.group(
                        "quantity"
                    )
                )

            except (
                TypeError,
                ValueError,
            ):
                continue

            if quantity < 0:
                continue

            return {
                "item_id": None,
                "product_query": product_query,
                "variant_query": None,
                "quantity": quantity,
                "location_id": None,
            }

    return None


def build_pre_routed_inventory_update(
    *,
    state: AgentState,
    available_capabilities: set[str],
) -> dict[str, Any] | None:
    """Pre-route an explicit inventory update."""

    if (
        "inventory.update"
        not in available_capabilities
    ):
        return None

    if (
        state.get(
            "requester_type"
        )
        != "owner"
    ):
        return None

    latest_message = state.get(
        "latest_message",
        "",
    )

    if not isinstance(
        latest_message,
        str,
    ):
        return None

    arguments = (
        extract_inventory_update_arguments(
            latest_message=latest_message,
        )
    )

    if arguments is None:
        return None

    product_query = arguments[
        "product_query"
    ]

    quantity = arguments[
        "quantity"
    ]

    detected_language = (
        detect_simple_language(
            latest_message
        )
    )

    return {
        "route": "tool",
        "capability_key": "inventory.update",
        "arguments": arguments,
        "normalized_user_request": (
            f"Set stock of {product_query} "
            f"to {quantity}"
        ),
        "detected_language": detected_language,
        "response_language": detected_language,
        "clarification_question": None,
        "confidence": 1.0,
        "decision_note": (
            "Explicit inventory update was "
            "deterministically identified from "
            "a product description and target "
            "quantity before LLM routing."
        ),
    }


def normalize_cart_request_text(
    value: str,
) -> str:
    """Normalize cart-action text for deterministic matching."""

    normalized = re.sub(
        r"[^a-z0-9\s]+",
        " ",
        value.casefold(),
    )

    return " ".join(
        normalized.split()
    )


def has_business_knowledge_intent(
    text: str,
) -> bool:
    """
    Detect likely policy/FAQ/business-knowledge requests.

    This function does not decide the final RAG route. It only prevents
    deterministic live-action pre-routing from swallowing a message that
    may require RAG + tool handling. The LLM router remains responsible
    for the final `rag` versus `rag_and_tool` decision.
    """

    if not isinstance(
        text,
        str,
    ):
        return False

    normalized = normalize_cart_request_text(
        text
    )

    direct_markers = (
        "return policy",
        "returns policy",
        "refund policy",
        "shipping policy",
        "delivery policy",
        "cancellation policy",
        "cancel policy",
        "exchange policy",
        "replacement policy",
        "warranty policy",
        "warranty",
        "store policy",
        "store policies",
        "faq",
        "faqs",
        "terms and conditions",
        "terms conditions",
        "business rules",
        "return rules",
        "refund rules",
        "shipping rules",
        "delivery rules",
    )

    if any(
        marker in normalized
        for marker in direct_markers
    ):
        return True

    informational_patterns = (
        r"\bcan\s+i\s+return\b",
        r"\bhow\s+(?:do|can)\s+i\s+return\b",
        r"\bhow\s+to\s+return\b",
        r"\breturn\s+(?:kaise|kese|kesy)\b",
        r"\brefund\s+(?:kaise|kese|kesy|kab)\b",
        r"\bhow\s+(?:do|can)\s+i\s+get\s+(?:a\s+)?refund\b",
        r"\bcan\s+i\s+get\s+(?:a\s+)?refund\b",
        r"\bshipping\s+(?:time|kitne\s+din|kitni\s+der)\b",
        r"\bdelivery\s+(?:time|kitne\s+din|kitni\s+der)\b",
        r"\bhow\s+long\s+(?:does|will)\s+(?:shipping|delivery)\b",
        r"\bcan\s+i\s+cancel\b",
        r"\bcan\s+we\s+cancel\b",
        r"\bis\s+(?:order\s+)?cancellation\s+(?:allowed|possible)\b",
        r"\bcancel\s+after\s+(?:shipping|shipment|dispatch|fulfillment)\b",
        r"\breturn\s+after\s+(?:delivery|shipping)\b",
    )

    return any(
        re.search(
            pattern,
            normalized,
            flags=re.IGNORECASE,
        )
        is not None
        for pattern in informational_patterns
    )


def has_cart_clear_intent(
    text: str,
) -> bool:
    """Return True for an explicit clear/empty-cart action."""

    if not isinstance(text, str):
        return False

    normalized = normalize_cart_request_text(
        text
    )

    markers = (
        "clear my cart",
        "clear the cart",
        "empty my cart",
        "empty the cart",
        "remove all items from my cart",
        "remove all items from cart",
        "remove everything from my cart",
        "remove everything from cart",
        "mera cart clear",
        "cart clear kar",
        "cart clear kr",
        "cart khali kar",
        "cart khaali kar",
        "cart empty kar",
        "cart empty kr",
        "sab items cart se remove",
        "cart se sab remove",
    )

    return any(
        marker in normalized
        for marker in markers
    )


def has_cart_get_intent(
    text: str,
) -> bool:
    """Return True for a live cart-summary request."""

    if not isinstance(text, str):
        return False

    normalized = normalize_cart_request_text(
        text
    )

    markers = (
        "show my cart",
        "show me my cart",
        "view my cart",
        "what is in my cart",
        "whats in my cart",
        "what s in my cart",
        "cart summary",
        "my cart summary",
        "mera cart dikhao",
        "meri cart dikhao",
        "cart dikhao",
        "cart me kya hai",
        "cart mein kya hai",
        "cart main kya hai",
        "mere cart me kya hai",
        "mere cart mein kya hai",
        "mere cart main kya hai",
    )

    return any(
        marker in normalized
        for marker in markers
    )


def extract_cart_add_request(
    text: str,
) -> dict[str, Any] | None:
    """Extract a human product reference for an add-to-cart action."""

    if not isinstance(text, str):
        return None

    normalized = normalize_human_text(
        text
    )

    patterns = (
        re.compile(
            r"""
            \badd\s+
            (?P<item>.+?)
            \s+to\s+(?:my\s+|the\s+)?cart
            \b
            """,
            flags=re.IGNORECASE | re.VERBOSE,
        ),
        re.compile(
            r"""
            (?P<item>.+?)
            \s+(?:ko\s+)?cart\s+(?:me|mein|main)\s+
            add
            (?:\s+(?:kar|kr))?
            (?:\s+do)?
            \b
            """,
            flags=re.IGNORECASE | re.VERBOSE,
        ),
        re.compile(
            r"""
            \bcart\s+(?:me|mein|main)\s+
            (?P<item>.+?)
            \s+add
            (?:\s+(?:kar|kr))?
            (?:\s+do)?
            \b
            """,
            flags=re.IGNORECASE | re.VERBOSE,
        ),
    )

    for pattern in patterns:
        match = pattern.search(
            normalized
        )

        if match is None:
            continue

        item_reference = " ".join(
            match.group("item").split()
        ).strip(" ,.:;-")

        item_reference = re.sub(
            r"^(?:please\s+|kindly\s+)",
            "",
            item_reference,
            flags=re.IGNORECASE,
        ).strip()

        quantity = 1

        leading_quantity = re.match(
            r"^(?P<quantity>\d+)\s*[x×]?\s+(?P<item>.+)$",
            item_reference,
            flags=re.IGNORECASE,
        )

        if leading_quantity is not None:
            parsed_quantity = int(
                leading_quantity.group(
                    "quantity"
                )
            )

            parsed_item = " ".join(
                leading_quantity.group(
                    "item"
                ).split()
            ).strip(" ,.:;-")

            if parsed_quantity >= 1 and parsed_item:
                quantity = parsed_quantity
                item_reference = parsed_item

        if (
            not item_reference
            or item_reference.casefold()
            in {
                "item",
                "product",
                "this",
                "this item",
                "this product",
                "it",
            }
        ):
            return None

        return {
            # cart.add_item already accepts a human product/variant
            # reference here. The Shopify connector resolves it to a
            # trusted ProductVariant before performing the mutation.
            "item_id": item_reference,
            "quantity": quantity,
        }

    return None


def extract_cart_update_request(
    text: str,
) -> dict[str, Any] | None:
    """Extract a product reference and target cart quantity."""

    if not isinstance(text, str):
        return None

    normalized = normalize_human_text(
        text
    )

    patterns = (
        re.compile(
            r"""
            (?:set|change|update)\s+
            (?P<item>.+?)
            \s+(?:quantity|qty)
            \s+(?:to|=)\s*
            (?P<quantity>\d+)
            \b
            """,
            flags=re.IGNORECASE | re.VERBOSE,
        ),
        re.compile(
            r"""
            (?P<item>.+?)
            \s+(?:ki|ka)\s+
            (?:quantity|qty)
            \s+(?P<quantity>\d+)
            \s*(?:kar\s*do|kardo|kr\s*do|krdo|karo)?
            \b
            """,
            flags=re.IGNORECASE | re.VERBOSE,
        ),
        re.compile(
            r"""
            (?:quantity|qty)\s+
            (?:of\s+)?
            (?P<item>.+?)
            \s+(?:to|=)\s*
            (?P<quantity>\d+)
            \b
            """,
            flags=re.IGNORECASE | re.VERBOSE,
        ),
    )

    for pattern in patterns:
        match = pattern.search(
            normalized
        )

        if match is None:
            continue

        item_reference = " ".join(
            match.group("item").split()
        ).strip(" ,.:;-")

        item_reference = re.sub(
            r"^(?:my\s+|the\s+)?cart\s+(?:item\s+)?",
            "",
            item_reference,
            flags=re.IGNORECASE,
        ).strip()

        item_reference = re.sub(
            r"\s+(?:in|inside|from)\s+(?:my\s+|the\s+)?cart$",
            "",
            item_reference,
            flags=re.IGNORECASE,
        ).strip()

        if (
            not item_reference
            or item_reference.casefold()
            in {
                "item",
                "product",
                "this",
                "this item",
                "this product",
                "it",
            }
        ):
            return None

        quantity = int(
            match.group(
                "quantity"
            )
        )

        if quantity < 1:
            return None

        return {
            "item_reference": item_reference,
            "line_index": None,
            "quantity": quantity,
        }

    return None


def extract_cart_remove_request(
    text: str,
) -> dict[str, Any] | None:
    """Extract a human product reference for cart removal."""

    if not isinstance(text, str):
        return None

    if has_cart_clear_intent(
        text
    ):
        return None

    normalized = normalize_human_text(
        text
    )

    index_match = re.search(
        r"""
        \b(?P<index>\d+)
        \s*(?:st|nd|rd|th)?
        \s*(?:wala|wali|item|one)?
        \b
        .*?
        \bcart\b
        .*?
        \b(?:remove|hata|nikal)
        """,
        normalized,
        flags=re.IGNORECASE | re.VERBOSE,
    )

    if index_match is not None:
        index = int(
            index_match.group(
                "index"
            )
        )

        if index >= 1:
            return {
                "item_reference": None,
                "line_index": index,
            }

    patterns = (
        re.compile(
            r"""
            \bremove\s+
            (?P<item>.+?)
            \s+from\s+(?:my\s+|the\s+)?cart
            \b
            """,
            flags=re.IGNORECASE | re.VERBOSE,
        ),
        re.compile(
            r"""
            (?P<item>.+?)
            \s+(?:my\s+|the\s+)?cart\s+se\s+
            (?:remove|hata|nikal)
            (?:\s+kar)?(?:\s+do)?
            \b
            """,
            flags=re.IGNORECASE | re.VERBOSE,
        ),
        re.compile(
            r"""
            \bcart\s+se\s+
            (?P<item>.+?)
            \s+(?:remove|hata|nikal)
            (?:\s+kar)?(?:\s+do)?
            \b
            """,
            flags=re.IGNORECASE | re.VERBOSE,
        ),
    )

    for pattern in patterns:
        match = pattern.search(
            normalized
        )

        if match is None:
            continue

        item_reference = " ".join(
            match.group("item").split()
        ).strip(" ,.:;-")

        item_reference = re.sub(
            r"^(?:please\s+|kindly\s+)",
            "",
            item_reference,
            flags=re.IGNORECASE,
        ).strip()

        if (
            item_reference
            and item_reference.casefold()
            not in {
                "item",
                "product",
                "this",
                "this item",
                "this product",
                "all",
                "all items",
                "everything",
            }
        ):
            return {
                "item_reference": item_reference,
                "line_index": None,
            }

    return None


def has_checkout_prepare_intent(
    text: str,
) -> bool:
    """Return True for an explicit hosted-checkout handoff request."""

    if not isinstance(text, str):
        return False

    normalized = normalize_cart_request_text(text)
    informational_markers = (
        "how does checkout work",
        "how to checkout",
        "checkout kaise",
        "checkout kese",
        "checkout kesy",
        "checkout policy",
    )
    if any(marker in normalized for marker in informational_markers):
        return False

    action_markers = (
        "checkout kar do",
        "checkout kr do",
        "checkout kardo",
        "checkout krdo",
        "checkout karo",
        "checkout kar dein",
        "checkout kar den",
        "proceed to checkout",
        "go to checkout",
        "take me to checkout",
        "open checkout",
        "start checkout",
        "checkout now",
        "ready to checkout",
        "order complete karna hai",
        "purchase complete karna hai",
        "payment page par le jao",
        "payment page pe le jao",
    )
    return any(marker in normalized for marker in action_markers)


def build_pre_routed_checkout_prepare(
    *,
    state: AgentState,
    available_capabilities: set[str],
) -> dict[str, Any] | None:
    """Pre-route an explicit customer checkout-handoff request."""

    if "checkout.prepare" not in available_capabilities:
        return None
    if state.get("requester_type") != "customer":
        return None

    latest_message = state.get("latest_message", "")
    if not isinstance(latest_message, str):
        return None
    if not has_checkout_prepare_intent(latest_message):
        return None

    detected_language = detect_simple_language(latest_message)
    return {
        "route": "tool",
        "capability_key": "checkout.prepare",
        "arguments": {},
        "normalized_user_request": "Prepare checkout for my current cart",
        "detected_language": detected_language,
        "response_language": detected_language,
        "clarification_question": None,
        "confidence": 1.0,
        "decision_note": (
            "An explicit checkout handoff request was deterministically "
            "identified. The trusted backend will inject and verify the "
            "active cart before returning a hosted checkout URL."
        ),
    }


def build_pre_routed_cart_action(
    *,
    state: AgentState,
    available_capabilities: set[str],
) -> dict[str, Any] | None:
    """
    Route add, clear, quantity, remove and cart-read requests deterministically.

    Cart IDs and line IDs are never created here. Trusted backend
    services inject the conversation cart and resolve live cart lines.
    """

    if state.get(
        "requester_type"
    ) != "customer":
        return None

    latest_message = state.get(
        "latest_message",
        "",
    )

    if not isinstance(
        latest_message,
        str,
    ):
        return None

    detected_language = (
        detect_simple_language(
            latest_message
        )
    )

    if has_cart_clear_intent(
        latest_message
    ):
        if (
            "cart.clear"
            not in available_capabilities
        ):
            return None

        return {
            "route": "tool",
            "capability_key": "cart.clear",
            "arguments": {},
            "normalized_user_request": (
                "Clear my current cart"
            ),
            "detected_language": detected_language,
            "response_language": detected_language,
            "clarification_question": None,
            "confidence": 1.0,
            "decision_note": (
                "An explicit clear-cart action was "
                "deterministically identified."
            ),
        }

    add_arguments = (
        extract_cart_add_request(
            latest_message
        )
    )

    if add_arguments is not None:
        if (
            "cart.add_item"
            not in available_capabilities
        ):
            return None

        return {
            "route": "tool",
            "capability_key": "cart.add_item",
            "arguments": add_arguments,
            "normalized_user_request": (
                "Add "
                f"{add_arguments['item_id']} "
                "to my cart"
            ),
            "detected_language": detected_language,
            "response_language": detected_language,
            "clarification_question": None,
            "confidence": 1.0,
            "decision_note": (
                "An explicit add-to-cart action was "
                "deterministically identified. The human "
                "product reference will be resolved by the "
                "connector; no model-generated platform ID "
                "is required."
            ),
        }

    update_arguments = (
        extract_cart_update_request(
            latest_message
        )
    )

    if update_arguments is not None:
        if (
            "cart.update_quantity"
            not in available_capabilities
        ):
            return None

        return {
            "route": "tool",
            "capability_key": (
                "cart.update_quantity"
            ),
            "arguments": update_arguments,
            "normalized_user_request": (
                "Update cart quantity of "
                f"{update_arguments['item_reference']} "
                f"to {update_arguments['quantity']}"
            ),
            "detected_language": detected_language,
            "response_language": detected_language,
            "clarification_question": None,
            "confidence": 1.0,
            "decision_note": (
                "A cart quantity update was "
                "deterministically identified using "
                "a human item reference."
            ),
        }

    remove_arguments = (
        extract_cart_remove_request(
            latest_message
        )
    )

    if remove_arguments is not None:
        if (
            "cart.remove_item"
            not in available_capabilities
        ):
            return None

        selected_reference = (
            remove_arguments.get(
                "item_reference"
            )
        )

        selected_index = (
            remove_arguments.get(
                "line_index"
            )
        )

        selection_text = (
            str(selected_reference)
            if selected_reference
            else f"cart item {selected_index}"
        )

        return {
            "route": "tool",
            "capability_key": (
                "cart.remove_item"
            ),
            "arguments": remove_arguments,
            "normalized_user_request": (
                f"Remove {selection_text} from my cart"
            ),
            "detected_language": detected_language,
            "response_language": detected_language,
            "clarification_question": None,
            "confidence": 1.0,
            "decision_note": (
                "A single-item cart removal was "
                "deterministically identified."
            ),
        }

    if has_cart_get_intent(
        latest_message
    ):
        if (
            "cart.get"
            not in available_capabilities
        ):
            return None

        return {
            "route": "tool",
            "capability_key": "cart.get",
            "arguments": {},
            "normalized_user_request": (
                "Show my current cart"
            ),
            "detected_language": detected_language,
            "response_language": detected_language,
            "clarification_question": None,
            "confidence": 1.0,
            "decision_note": (
                "A live cart-summary request was "
                "deterministically identified."
            ),
        }

    return None


def normalize_order_reference_for_match(
    value: Any,
) -> str:
    """Normalize a customer-visible order reference for comparison."""

    if not isinstance(
        value,
        str,
    ):
        return ""

    normalized_value = (
        normalize_human_text(
            value
        )
        .casefold()
    )

    normalized_value = re.sub(
        r"^order\s*",
        "",
        normalized_value,
    )

    return re.sub(
        r"[^a-z0-9]+",
        "",
        normalized_value,
    )


def extract_explicit_order_reference(
    text: str,
) -> str | None:
    """
    Extract an explicit human-visible order reference.

    Platform GIDs are never extracted from customer text.
    """

    if not isinstance(
        text,
        str,
    ):
        return None

    normalized_text = (
        normalize_human_text(
            text
        )
    )

    if not normalized_text:
        return None

    hash_match = re.search(
        r"""
        \#
        (?P<reference>
            [A-Za-z0-9_-]*\d+[A-Za-z0-9_-]*
        )
        """,
        normalized_text,
        flags=re.VERBOSE,
    )

    if hash_match is not None:
        return (
            "#"
            + hash_match.group(
                "reference"
            )
        )

    order_match = re.search(
        r"""
        \border
        \s*
        (?:
            number
            |no
            |num
            |#
        )?
        \s*
        [:=-]?
        \s*
        (?P<reference>
            [A-Za-z0-9_-]*\d+[A-Za-z0-9_-]*
        )
        \b
        """,
        normalized_text,
        flags=(
            re.IGNORECASE
            | re.VERBOSE
        ),
    )

    if order_match is not None:
        return order_match.group(
            "reference"
        )

    return None


def has_order_cancel_action_intent(
    text: str,
) -> bool:
    """
    Return True for a clear order-cancellation action request.

    Informational cancellation questions are not treated as actions.
    """

    if not isinstance(
        text,
        str,
    ):
        return False

    normalized_text = (
        normalize_human_text(
            text
        )
        .casefold()
    )

    if (
        "order"
        not in normalized_text
        or "cancel"
        not in normalized_text
    ):
        return False

    informational_markers = (
        "how to cancel",
        "how do i cancel",
        "how can i cancel",
        "how can we cancel",
        "can i cancel",
        "can we cancel",
        "can this order be cancelled",
        "can this order be canceled",
        "is cancellation possible",
        "is order cancellation possible",
        "kaise cancel",
        "kese cancel",
        "kesy cancel",
        "cancel kaise",
        "cancel kese",
        "cancel kesy",
        "cancellation policy",
        "cancel policy",
        "cancel after shipping",
        "cancel after shipment",
        "cancel after dispatch",
        "cancel after fulfillment",
        "eligible for cancellation",
    )

    if any(
        marker in normalized_text
        for marker in informational_markers
    ):
        return False

    action_markers = (
        "cancel my order",
        "cancel the order",
        "cancel this order",
        "cancel order",
        "order cancel",
        "order ko cancel",
        "order cancel kar",
        "order cancel kr",
        "order cancel kardo",
        "order cancel krdo",
        "want to cancel",
        "wanna cancel",
    )

    return any(
        marker in normalized_text
        for marker in action_markers
    )


def has_order_status_intent(
    text: str,
) -> bool:
    """
    Return True for a live order-status or tracking request.

    Status requests are intentionally detected before trusted
    cancellation follow-ups so stale cancellation context cannot
    turn a read-only status question into a write action.
    """

    if not isinstance(
        text,
        str,
    ):
        return False

    normalized_text = (
        normalize_human_text(
            text
        )
        .casefold()
    )

    compact_text = re.sub(
        r"[^a-z0-9#]+",
        " ",
        normalized_text,
    ).strip()

    explicit_reference = (
        extract_explicit_order_reference(
            text
        )
    )

    if (
        "status" in compact_text
        and (
            "order" in compact_text
            or explicit_reference is not None
        )
    ):
        return True

    direct_markers = (
        "track my order",
        "track order",
        "order tracking",
        "tracking status",
        "where is my order",
        "wheres my order",
        "where my order",
        "shipping status",
        "shipment status",
        "delivery status",
        "order shipped",
        "order fulfill",
        "order fulfil",
        "order kahan hai",
        "order kaha hai",
        "order kidhar hai",
        "order kahan tak",
        "order kaha tak",
        "order kidhar tak",
        "order pohancha",
        "order pohncha",
        "order pohanch",
        "order pohnch",
        "order kab aye",
        "order kab aay",
    )

    return any(
        marker in compact_text
        for marker in direct_markers
    )


def get_trusted_order_candidates(
    state: AgentState,
) -> list[dict[str, Any]]:
    """Return backend-produced trusted order candidates."""

    trusted_context = state.get(
        "trusted_context",
        {},
    )

    if not isinstance(
        trusted_context,
        dict,
    ):
        return []

    order_cancel_context = (
        trusted_context.get(
            "order_cancel_context"
        )
    )

    if not isinstance(
        order_cancel_context,
        dict,
    ):
        return []

    raw_orders = order_cancel_context.get(
        "orders"
    )

    if not isinstance(
        raw_orders,
        list,
    ):
        return []

    trusted_orders: list[
        dict[str, Any]
    ] = []

    for raw_order in raw_orders:
        if not isinstance(
            raw_order,
            dict,
        ):
            continue

        order_id = raw_order.get(
            "order_id"
        )

        order_name = raw_order.get(
            "order_name"
        )

        if not (
            isinstance(
                order_id,
                str,
            )
            and order_id.strip()
            and isinstance(
                order_name,
                str,
            )
            and order_name.strip()
        ):
            continue

        trusted_orders.append(
            raw_order
        )

    return trusted_orders


def extract_order_selection_index(
    text: str,
) -> int | None:
    """Extract a 1-based order-selection index."""

    if not isinstance(
        text,
        str,
    ):
        return None

    normalized_text = (
        normalize_human_text(
            text
        )
        .casefold()
        .strip(
            " .,!?:;-"
        )
    )

    number_match = re.fullmatch(
        r"""
        (?:
            order\s*
        )?
        (?P<index>\d+)
        (?:
            st|nd|rd|th
        )?
        (?:
            \s*
            (?:
                wala
                |wali
                |one
                |order
                |number
                |no
            )
        )?
        """,
        normalized_text,
        flags=re.VERBOSE,
    )

    if number_match is not None:
        try:
            return int(
                number_match.group(
                    "index"
                )
            )

        except (
            TypeError,
            ValueError,
        ):
            return None

    word_indexes = {
        "first": 1,
        "first one": 1,
        "pehla": 1,
        "pehla wala": 1,
        "pehli": 1,
        "pehli wali": 1,

        "second": 2,
        "second one": 2,
        "dusra": 2,
        "dusra wala": 2,
        "doosra": 2,
        "doosra wala": 2,
        "dosra": 2,
        "dosra wala": 2,

        "third": 3,
        "third one": 3,
        "teesra": 3,
        "teesra wala": 3,
        "tisra": 3,
        "tisra wala": 3,

        "fourth": 4,
        "fourth one": 4,
        "chautha": 4,
        "chautha wala": 4,

        "fifth": 5,
        "fifth one": 5,
        "panchwa": 5,
        "panchwa wala": 5,
    }

    return word_indexes.get(
        normalized_text
    )


def is_single_order_affirmative(
    text: str,
) -> bool:
    """Detect acceptance of the single previously shown order."""

    if not isinstance(
        text,
        str,
    ):
        return False

    normalized_text = (
        normalize_human_text(
            text
        )
        .casefold()
    )

    # Collapse punctuation so replies such as:
    # "Haan, ye order cancel kar do."
    # match the same way as:
    # "haan ye order cancel kar do"
    normalized_text = re.sub(
        r"[^a-z0-9#]+",
        " ",
        normalized_text,
    ).strip()

    exact_affirmatives = {
        "yes",
        "yeah",
        "yep",
        "confirm",
        "confirmed",
        "ok",
        "okay",
        "haan",
        "han",
        "ji",
        "jee",
        "g",
        "kar do",
        "kardo",
        "kr do",
        "krdo",
        "cancel it",
        "cancel this",
        "cancel this one",
        "cancel this order",
        "cancel the order",
        "cancel kar do",
        "cancel kardo",
        "cancel kr do",
        "cancel krdo",
        "yes cancel it",
        "yes cancel this order",
        "haan cancel kar do",
        "han cancel kar do",
        "haan ye order cancel kar do",
        "han ye order cancel kar do",
        "haan is order ko cancel kar do",
        "han is order ko cancel kar do",
        "ye order cancel kar do",
        "is order ko cancel kar do",
    }

    if normalized_text in exact_affirmatives:
        return True

    affirmative_pattern = re.compile(
        r"\b(?:yes|yeah|yep|haan|han|ji|jee|ok|okay|confirm|confirmed)\b",
        flags=re.IGNORECASE,
    )

    cancellation_pattern = re.compile(
        r"""
        (?:
            \bcancel\b
            |
            \b(?:kar|kr)\s*do\b
            |
            \bkardo\b
            |
            \bkrdo\b
        )
        """,
        flags=(
            re.IGNORECASE
            | re.VERBOSE
        ),
    )

    return bool(
        affirmative_pattern.search(
            normalized_text
        )
        and cancellation_pattern.search(
            normalized_text
        )
    )


def select_trusted_order_candidate(
    *,
    state: AgentState,
    latest_message: str,
) -> tuple[
    dict[str, Any],
    int,
    str,
] | None:
    """Resolve a reply against previously trusted order candidates."""

    candidates = (
        get_trusted_order_candidates(
            state
        )
    )

    if not candidates:
        return None

    explicit_reference = (
        extract_explicit_order_reference(
            latest_message
        )
    )

    if explicit_reference is not None:
        normalized_reference = (
            normalize_order_reference_for_match(
                explicit_reference
            )
        )

        reference_matches: list[
            tuple[
                dict[str, Any],
                int,
            ]
        ] = []

        for index, candidate in enumerate(
            candidates,
            start=1,
        ):
            order_name = candidate.get(
                "order_name"
            )

            normalized_order_name = (
                normalize_order_reference_for_match(
                    order_name
                )
            )

            if (
                normalized_reference
                and normalized_reference
                == normalized_order_name
            ):
                reference_matches.append(
                    (
                        candidate,
                        index,
                    )
                )

        if len(
            reference_matches
        ) == 1:
            candidate, index = (
                reference_matches[0]
            )

            return (
                candidate,
                index,
                "trusted_order_reference",
            )

    selected_index = (
        extract_order_selection_index(
            latest_message
        )
    )

    if (
        selected_index is not None
        and 1
        <= selected_index
        <= len(
            candidates
        )
    ):
        return (
            candidates[
                selected_index - 1
            ],
            selected_index,
            "trusted_order_index",
        )

    if (
        len(
            candidates
        ) == 1
        and is_single_order_affirmative(
            latest_message
        )
    ):
        return (
            candidates[0],
            1,
            "single_trusted_order_affirmation",
        )

    return None



def build_pre_routed_order_status(
    *,
    state: AgentState,
    available_capabilities: set[str],
) -> dict[str, Any] | None:
    """Pre-route a verified customer's live order-status request."""

    if (
        "orders.list"
        not in available_capabilities
    ):
        return None

    if (
        state.get(
            "requester_type"
        )
        != "customer"
    ):
        return None

    latest_message = state.get(
        "latest_message",
        "",
    )

    if not isinstance(
        latest_message,
        str,
    ):
        return None

    if not has_order_status_intent(
        latest_message
    ):
        return None

    order_reference = (
        extract_explicit_order_reference(
            latest_message
        )
    )

    arguments: dict[str, Any] = {
        "limit": 10,
        "purpose": "status",
    }

    if order_reference is not None:
        arguments[
            "order_reference"
        ] = order_reference

    detected_language = (
        detect_simple_language(
            latest_message
        )
    )

    normalized_request = (
        f"Show the current status of my order {order_reference}"
        if order_reference is not None
        else "Show the current status of my recent orders"
    )

    return {
        "route": "tool",
        "capability_key": "orders.list",
        "arguments": arguments,
        "normalized_user_request": normalized_request,
        "detected_language": detected_language,
        "response_language": detected_language,
        "clarification_question": None,
        "confidence": 1.0,
        "decision_note": (
            "A live order-status request was deterministically "
            "identified before cancellation follow-up routing. "
            "Only the verified customer's orders will be read."
        ),
    }


def build_pre_routed_order_selection(
    *,
    state: AgentState,
    available_capabilities: set[str],
) -> dict[str, Any] | None:
    """Route a selection from a previous trusted orders.list result."""

    if (
        "orders.cancel"
        not in available_capabilities
    ):
        return None

    if (
        state.get(
            "requester_type"
        )
        != "customer"
    ):
        return None

    latest_message = state.get(
        "latest_message",
        "",
    )

    if not isinstance(
        latest_message,
        str,
    ):
        return None

    selection = (
        select_trusted_order_candidate(
            state=state,
            latest_message=latest_message,
        )
    )

    if selection is None:
        return None

    (
        candidate,
        selected_index,
        selection_reason,
    ) = selection

    order_name = candidate.get(
        "order_name"
    )

    if not (
        isinstance(
            order_name,
            str,
        )
        and order_name.strip()
    ):
        return None

    order_name = order_name.strip()

    detected_language = (
        detect_simple_language(
            latest_message
        )
    )

    return {
        "route": "tool",
        "capability_key": "orders.cancel",
        "arguments": {
            "order_reference": order_name,
            "selection_source": (
                "trusted_order_cancel_context"
            ),
            "selected_order_index": (
                selected_index
            ),
        },
        "normalized_user_request": (
            f"Cancel my order {order_name}"
        ),
        "detected_language": detected_language,
        "response_language": detected_language,
        "clarification_question": None,
        "confidence": 1.0,
        "decision_note": (
            "The customer selected an order from "
            "backend-produced trusted order candidates "
            f"using {selection_reason}."
        ),
    }


def build_pre_routed_explicit_order_cancel(
    *,
    state: AgentState,
    available_capabilities: set[str],
) -> dict[str, Any] | None:
    """Route an explicit customer-visible order cancellation."""

    if (
        "orders.cancel"
        not in available_capabilities
    ):
        return None

    if (
        state.get(
            "requester_type"
        )
        != "customer"
    ):
        return None

    latest_message = state.get(
        "latest_message",
        "",
    )

    if not isinstance(
        latest_message,
        str,
    ):
        return None

    if not has_order_cancel_action_intent(
        latest_message
    ):
        return None

    order_reference = (
        extract_explicit_order_reference(
            latest_message
        )
    )

    if order_reference is None:
        return None

    detected_language = (
        detect_simple_language(
            latest_message
        )
    )

    return {
        "route": "tool",
        "capability_key": "orders.cancel",
        "arguments": {
            "order_reference": (
                order_reference
            ),
            "selection_source": (
                "explicit_customer_order_reference"
            ),
        },
        "normalized_user_request": (
            f"Cancel my order {order_reference}"
        ),
        "detected_language": detected_language,
        "response_language": detected_language,
        "clarification_question": None,
        "confidence": 1.0,
        "decision_note": (
            "An explicit customer-visible order reference "
            "was provided with a clear cancellation request. "
            "Ownership will be verified against the connected "
            "store before execution."
        ),
    }


def build_pre_routed_order_cancel_start(
    *,
    state: AgentState,
    available_capabilities: set[str],
) -> dict[str, Any] | None:
    """
    Start order cancellation discovery when no order number exists.
    """

    if (
        "orders.list"
        not in available_capabilities
    ):
        return None

    if (
        state.get(
            "requester_type"
        )
        != "customer"
    ):
        return None

    latest_message = state.get(
        "latest_message",
        "",
    )

    if not isinstance(
        latest_message,
        str,
    ):
        return None

    if not has_order_cancel_action_intent(
        latest_message
    ):
        return None

    explicit_reference = (
        extract_explicit_order_reference(
            latest_message
        )
    )

    if explicit_reference is not None:
        return None

    detected_language = (
        detect_simple_language(
            latest_message
        )
    )

    return {
        "route": "tool",
        "capability_key": "orders.list",
        "arguments": {
            "limit": 10,
            "purpose": "cancellation",
        },
        "normalized_user_request": (
            "List my recent orders so I can "
            "choose which order to cancel"
        ),
        "detected_language": detected_language,
        "response_language": detected_language,
        "clarification_question": None,
        "confidence": 1.0,
        "decision_note": (
            "The customer requested order cancellation "
            "without providing an order reference. "
            "The verified customer's own orders will be "
            "listed first instead of asking for a platform ID."
        ),
    }


async def request_route_decision(
    state: AgentState,
) -> AgentRouteDecision:
    """
    Request and validate a routing decision from the LLM.

    Only safe router context is passed into the prompt.
    """

    json_model = (
        get_json_chat_model()
    )

    base_messages = [
        SystemMessage(
            content=(
                AGENT_ROUTER_SYSTEM_PROMPT
            )
        ),
        HumanMessage(
            content=(
                build_router_user_prompt(
                    latest_message=(
                        state[
                            "latest_message"
                        ]
                    ),
                    history=(
                        state.get(
                            "history",
                            [],
                        )
                    ),
                    available_capabilities=(
                        state.get(
                            "available_capabilities",
                            [],
                        )
                    ),
                    requester_type=(
                        state.get(
                            "requester_type"
                        )
                    ),
                    trusted_context=(
                        state.get(
                            "trusted_context",
                            {},
                        )
                    ),
                )
            )
        ),
    ]

    maximum_attempts = max(
        1,
        settings.agent_router_max_attempts,
    )

    previous_output: str | None = None
    previous_error: str | None = None

    for attempt_number in range(
        1,
        maximum_attempts + 1,
    ):
        messages = list(
            base_messages
        )

        if (
            previous_output is not None
            and previous_error is not None
        ):
            retry_payload = {
                "previous_output": (
                    previous_output[:3000]
                ),
                "validation_error": (
                    previous_error[:1000]
                ),
                "instruction": (
                    "Return a corrected JSON "
                    "object only."
                ),
            }

            messages.append(
                HumanMessage(
                    content=(
                        "The previous router "
                        "response was invalid.\n"
                        "Correct it and return "
                        "JSON only.\n\n"
                        f"{json.dumps(
                            retry_payload,
                            ensure_ascii=False,
                        )}"
                    )
                )
            )

        response = (
            await json_model.ainvoke(
                messages
            )
        )

        raw_output = (
            extract_message_text(
                response
            )
        )

        try:
            parsed_output = (
                parse_json_object(
                    raw_output
                )
            )

            return (
                AgentRouteDecision
                .model_validate(
                    parsed_output
                )
            )

        except (
            ValueError,
            TypeError,
        ) as exc:
            previous_output = raw_output
            previous_error = str(
                exc
            )

            if (
                attempt_number
                >= maximum_attempts
            ):
                raise (
                    AgentRouterModelOutputError(
                        "Groq Qwen repeatedly "
                        "returned an invalid "
                        "routing response."
                    )
                ) from exc

    raise AgentRouterModelOutputError(
        "Groq Qwen did not return "
        "a routing response."
    )


def recover_explicit_inventory_update(
    *,
    state: AgentState,
    decision: AgentRouteDecision,
    available_capabilities: set[str],
) -> dict[str, Any] | None:
    """Recover an explicit inventory update from bad LLM routing."""

    if (
        "inventory.update"
        not in available_capabilities
    ):
        return None

    if (
        state.get(
            "requester_type"
        )
        != "owner"
    ):
        return None

    if (
        decision.route
        != "clarification"
    ):
        return None

    recovered_arguments = (
        extract_inventory_update_arguments(
            latest_message=(
                state[
                    "latest_message"
                ]
            ),
            normalized_user_request=(
                decision
                .normalized_user_request
            ),
        )
    )

    if recovered_arguments is None:
        return None

    return {
        "route": "tool",
        "capability_key": "inventory.update",
        "arguments": recovered_arguments,
        "normalized_user_request": (
            decision.normalized_user_request
        ),
        "detected_language": (
            decision.detected_language
        ),
        "response_language": (
            decision.response_language
        ),
        "clarification_question": None,
        "confidence": max(
            decision.confidence,
            0.98,
        ),
        "decision_note": (
            "Explicit inventory update recovered "
            "from a clear product description "
            "and target quantity."
        ),
    }


async def route_message_node(
    state: AgentState,
) -> dict[str, Any]:
    """
    Understand and classify the latest message.

    Priority:
    1. Possible business-knowledge combinations -> LLM router
    2. Explicit inventory update
    3. Explicit inventory check
    4. Generic product/catalog listing
    5. Explicit checkout handoff
    6. Deterministic cart management, including add-to-cart
    7. Live order status/tracking
    8. Trusted previous-order cancellation selection
    9. Explicit order cancellation
    10. Generic order cancellation discovery
    11. LLM routing
    """

    available_capabilities = set(
        state.get(
            "available_capabilities",
            [],
        )
    )
    latest_message = state.get(
        "latest_message",
        "",
    )

    defer_deterministic_actions = (
        isinstance(
            latest_message,
            str,
        )
        and has_business_knowledge_intent(
            latest_message
        )
    )

    if not defer_deterministic_actions:
        pre_routed_inventory_update = (
            build_pre_routed_inventory_update(
                state=state,
                available_capabilities=(
                    available_capabilities
                ),
            )
        )

        if (
            pre_routed_inventory_update
            is not None
        ):
            return (
                pre_routed_inventory_update
            )

        pre_routed_inventory_check = (
            build_pre_routed_inventory_check(
                state=state,
                available_capabilities=(
                    available_capabilities
                ),
            )
        )

        if (
            pre_routed_inventory_check
            is not None
        ):
            return (
                pre_routed_inventory_check
            )

        pre_routed_product_catalog_list = (
            build_pre_routed_product_catalog_list(
                state=state,
                available_capabilities=(
                    available_capabilities
                ),
            )
        )

        if (
            pre_routed_product_catalog_list
            is not None
        ):
            return (
                pre_routed_product_catalog_list
            )

        pre_routed_checkout_prepare = (
            build_pre_routed_checkout_prepare(
                state=state,
                available_capabilities=(available_capabilities),
            )
        )

        if pre_routed_checkout_prepare is not None:
            return pre_routed_checkout_prepare

        pre_routed_cart_action = (
            build_pre_routed_cart_action(
                state=state,
                available_capabilities=(
                    available_capabilities
                ),
            )
        )

        if (
            pre_routed_cart_action
            is not None
        ):
            return (
                pre_routed_cart_action
            )

        pre_routed_order_status = (
            build_pre_routed_order_status(
                state=state,
                available_capabilities=(
                    available_capabilities
                ),
            )
        )

        if (
            pre_routed_order_status
            is not None
        ):
            return (
                pre_routed_order_status
            )

        pre_routed_order_selection = (
            build_pre_routed_order_selection(
                state=state,
                available_capabilities=(
                    available_capabilities
                ),
            )
        )

        if (
            pre_routed_order_selection
            is not None
        ):
            return (
                pre_routed_order_selection
            )

        pre_routed_explicit_order_cancel = (
            build_pre_routed_explicit_order_cancel(
                state=state,
                available_capabilities=(
                    available_capabilities
                ),
            )
        )

        if (
            pre_routed_explicit_order_cancel
            is not None
        ):
            return (
                pre_routed_explicit_order_cancel
            )

        pre_routed_order_cancel_start = (
            build_pre_routed_order_cancel_start(
                state=state,
                available_capabilities=(
                    available_capabilities
                ),
            )
        )

        if (
            pre_routed_order_cancel_start
            is not None
        ):
            return (
                pre_routed_order_cancel_start
            )


    decision = (
        await request_route_decision(
            state
        )
    )

    recovered_inventory_update = (
        None
        if defer_deterministic_actions
        else recover_explicit_inventory_update(
            state=state,
            decision=decision,
            available_capabilities=(
                available_capabilities
            ),
        )
    )

    if (
        recovered_inventory_update
        is not None
    ):
        return (
            recovered_inventory_update
        )

    if (
        decision.capability_key
        is not None
        and decision.capability_key
        not in available_capabilities
    ):
        return {
            "route": "clarification",
            "capability_key": None,
            "arguments": {},
            "normalized_user_request": (
                decision
                .normalized_user_request
            ),
            "detected_language": (
                decision
                .detected_language
            ),
            "response_language": (
                decision
                .response_language
            ),
            "clarification_question": (
                build_unavailable_action_question(
                    decision
                    .response_language
                )
            ),
            "confidence": 0.0,
            "decision_note": (
                "The selected capability is "
                "unavailable for the connected "
                "system."
            ),
        }

    return {
        "route": (
            decision.route
        ),
        "capability_key": (
            decision.capability_key
        ),
        "arguments": (
            decision.arguments
        ),
        "normalized_user_request": (
            decision
            .normalized_user_request
        ),
        "detected_language": (
            decision
            .detected_language
        ),
        "response_language": (
            decision
            .response_language
        ),
        "clarification_question": (
            decision
            .clarification_question
        ),
        "confidence": (
            decision.confidence
        ),
        "decision_note": (
            decision.decision_note
        ),
    }


async def general_route_node(
    state: AgentState,
) -> dict[str, str]:
    """Mark the request for general response generation."""

    del state

    return {
        "workflow_status": (
            "general_response_required"
        )
    }


async def tool_route_node(
    state: AgentState,
) -> dict[str, str]:
    """Mark the request for capability execution."""

    del state

    return {
        "workflow_status": (
            "tool_execution_required"
        )
    }


async def rag_route_node(
    state: AgentState,
) -> dict[str, str]:
    """Mark the request for knowledge retrieval."""

    del state

    return {
        "workflow_status": (
            "rag_retrieval_required"
        )
    }


async def rag_and_tool_route_node(
    state: AgentState,
) -> dict[str, str]:
    """Mark the request for RAG and tool execution."""

    del state

    return {
        "workflow_status": (
            "rag_and_tool_required"
        )
    }


async def clarification_route_node(
    state: AgentState,
) -> dict[str, str]:
    """Mark the request as requiring clarification."""

    del state

    return {
        "workflow_status": (
            "clarification_required"
        )
    }


def select_route(
    state: AgentState,
) -> Literal[
    "general",
    "tool",
    "rag",
    "rag_and_tool",
    "clarification",
]:
    """Select the next LangGraph node."""

    route = state.get(
        "route",
        "clarification",
    )

    if route in {
        "general",
        "tool",
        "rag",
        "rag_and_tool",
        "clarification",
    }:
        return route

    return "clarification"