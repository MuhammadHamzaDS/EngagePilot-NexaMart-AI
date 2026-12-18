"""Persistent in-chat COD checkout state helpers."""

from datetime import datetime, timedelta, timezone

KEY = "in_chat_checkout_v1"
SESSION_MINUTES = 30

FIELDS = (
    "recipient_name",
    "phone_number",
    "address_line_1",
    "city",
    "province",
)

def now_utc():
    return datetime.now(timezone.utc)

def start_checkout(metadata):
    """Start checkout without altering unrelated metadata."""
    result = dict(metadata or {})
    result[KEY] = {
        "status": "collecting",
        "payment_method": "CASH_ON_DELIVERY",
        "details": {},
        "expires_at": (
            now_utc() + timedelta(minutes=SESSION_MINUTES)
        ).isoformat(),
    }
    return result

def get_checkout(metadata):
    """Return active checkout state, or None."""
    state = (metadata or {}).get(KEY)

    if not isinstance(state, dict):
        return None

    if state.get("status") not in (
        "collecting",
        "loading_addresses",
        "address_selection",
        "address_selected",
        "shipping_options",
        "shipping_selected",
        "quote_ready",
        "review",
        "awaiting_confirmation",
    ):
        return None

    try:
        expires_at = datetime.fromisoformat(
            state["expires_at"]
        )
        if expires_at.tzinfo is None:
            return None
        if now_utc() >= expires_at:
            return None
    except (KeyError, ValueError, TypeError):
        return None

    return state

def update_checkout(metadata, **details):
    """Save approved delivery fields in an active session."""
    state = get_checkout(metadata)

    if state is None:
        raise ValueError("Checkout session expired or missing.")

    updated = dict(metadata or {})
    new_state = dict(state)
    current_details = dict(state.get("details") or {})

    for field, value in details.items():
        if field not in FIELDS:
            raise ValueError("Unsupported checkout field.")

        if not isinstance(value, str):
            raise ValueError("Checkout value must be text.")

        value = value.strip()
        if not value or len(value) > 255:
            raise ValueError("Invalid checkout value.")

        current_details[field] = value

    new_state["details"] = current_details
    updated[KEY] = new_state
    return updated

def next_missing_field(metadata):
    """Find the next delivery detail to ask for."""
    state = get_checkout(metadata)

    if state is None:
        return None

    details = state.get("details") or {}

    for field in FIELDS:
        if not details.get(field):
            return field

    return None

def clear_checkout(metadata):
    """Remove checkout state while preserving other metadata."""
    updated = dict(metadata or {})
    updated.pop(KEY, None)
    return updated
