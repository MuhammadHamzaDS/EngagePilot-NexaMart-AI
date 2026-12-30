"""Deterministic delivery-detail collection for in-chat COD checkout."""

import re

from app.services.checkout_session import (
    clear_checkout,
    get_checkout,
    next_missing_field,
    start_checkout,
    update_checkout,
)

START_PHRASES = (
    "checkout karo",
    "checkout kar do",
    "checkout krdo",
    "checkout kardo",
    "start checkout",
    "proceed to checkout",
    "place my order",
    "order place karo",
    "order place krdo",
    "mera order place karo",
    "mujhe order karna hai",
)

CANCEL_PHRASES = (
    "cancel checkout",
    "checkout cancel",
    "order mat karo",
    "checkout band karo",
)

QUESTIONS = {
    "recipient_name": "Delivery ke liye apna full name bata dein.",
    "phone_number": "Apna mobile number bata dein.",
    "address_line_1": "Apna complete delivery address bata dein.",
    "city": "Delivery city ka naam bata dein.",
    "province": "Apna province bata dein, jaise Punjab.",
}

def normalize(text):
    return " ".join(str(text).strip().lower().split())

def is_start(text):
    value = normalize(text)
    return value in {"checkout", "check out", "checkout kr do", "checkout shuru karo"} or any(phrase in value for phrase in START_PHRASES)

def is_cancel(text):
    value = normalize(text)
    return any(phrase in value for phrase in CANCEL_PHRASES)

def valid_detail(field, value):
    value = value.strip()

    if not value or len(value) > 255:
        return False

    if field == "phone_number":
        digits = re.sub(r"[\s-]", "", value)
        return bool(
            re.fullmatch(r"03\d{9}", digits)
            or re.fullmatch(r"\+923\d{9}", digits)
        )

    if field in ("recipient_name", "city", "province"):
        return (
            2 <= len(value) <= 100
            and bool(re.fullmatch(
                r"[\w\s.\-']+", value, flags=re.UNICODE
            ))
            and any(character.isalpha() for character in value)
        )

    return len(value) >= 8

def handle_turn(metadata, message, verified_customer):
    """Return (updated_metadata, reply, handled).

    Does not execute checkout, create an address or place an order.
    """
    original = dict(metadata or {})
    state = get_checkout(original)
    text = str(message or "").strip()

    if state is not None and is_cancel(text):
        return (
            clear_checkout(original),
            "Checkout cancel ho gaya. Aapka cart safe hai.",
            True,
        )

    if state is None:
        if not is_start(text):
            return original, None, False

        if verified_customer is not True:
            return (
                original,
                "Order place karne ke liye pehle account login karein.",
                True,
            )

        updated = start_checkout(original)
        return updated, QUESTIONS["recipient_name"], True

    if verified_customer is not True:
        return (
            clear_checkout(original),
            "Customer verification required. Please login again.",
            True,
        )

    if state.get("status") == "loading_addresses":
        return (
            original,
            "Saved addresses load ho rahe hain. "
            "Agar list nahi aayi to checkout cancel karke "
            "dobara start karein.",
            True,
        )

    if state.get("status") == "address_selection":
        from app.services.checkout_saved_addresses import (
            select_choice,
            format_choices,
        )

        choices = state.get("saved_addresses") or []
        selection = select_choice(choices, text)

        if selection == "new":
            updated = dict(original)
            new_state = dict(state)
            new_state["status"] = "collecting"
            new_state["details"] = {}
            new_state.pop("selected_address_id", None)
            updated["in_chat_checkout_v1"] = new_state
            return updated, QUESTIONS["recipient_name"], True

        if selection is None:
            return (
                original,
                "Please select an address.\n\n"
                + format_choices(choices),
                True,
            )

        selected = next(
            (item for item in choices if item["id"] == selection),
            None,
        )

        if selected is None:
            return original, format_choices(choices), True

        updated = dict(original)
        new_state = dict(state)
        new_state["status"] = "address_selected"
        new_state["selected_address_id"] = selected["id"]
        updated["in_chat_checkout_v1"] = new_state

        return (
            updated,
            "Saved address selected: "
            + selected["address_line_1"]
            + ", "
            + selected["city"]
            + ". Next: calculate real Django COD shipping quote. "
            "No order has been placed.",
            True,
        )

    if state.get("status") == "shipping_options":
        methods = state.get("shipping_methods") or []
        choice = normalize(text)

        if choice.startswith("method "):
            choice = choice[7:].strip()

        # Optionally enter a coupon together with the selected shipping method.
        match = re.fullmatch(r"([0-9]{1,3})(?: (?:coupon |code )?([a-z0-9_-]{1,50}))?", choice)
        if not match:
            return (
                original,
                "Shipping method number select karein, jaise 1.",
                True,
            )

        number = int(match[1])

        if number < 1 or number > len(methods):
            return (
                original,
                "Invalid shipping option. 1 se available "
                "method number select karein.",
                True,
            )

        method = methods[number - 1]
        updated = dict(original)
        new_state = dict(state)
        new_state["shipping_method_code"] = method["code"]
        new_state["coupon_code"] = (match[2] or "").upper()
        new_state["status"] = "shipping_selected"
        updated["in_chat_checkout_v1"] = new_state

        return (
            updated,
            "Shipping selected: " + method["name"]
            + " (PKR " + method["shipping_fee"]
            + "). Ab final COD total calculate karna hai. "
            "Order abhi place nahi hua.",
            True,
        )

    if state.get("status") == "quote_ready":
        command = normalize(text)
        coupon = re.fullmatch(r"(?:apply |lagao )?(?:coupon|code) ([a-z0-9_-]{1,50})(?: lagao| apply karo)?", command)
        if coupon or command in {"remove coupon", "coupon hatao"}:
            refreshed = dict(state, status="shipping_selected",
                             coupon_code=coupon[1].upper() if coupon else "")
            refreshed.pop("quote", None)
            return dict(original, in_chat_checkout_v1=refreshed), "Updating total.", True
        if command == "confirm order":
            return original, "Processing order confirmation.", True

        # Unrelated messages must use their normal capabilities.
        return original, None, False

    if state.get("status") == "shipping_selected":
        if normalize(text) in {"retry shipping", "retry", "shipping options"}:
            retry = dict(state, status="shipping_options", coupon_code="")
            methods = retry.get("shipping_methods", [])
            return dict(original, in_chat_checkout_v1=retry), "Select shipping again (e.g. 1 or 1 CODE):\n" + "\n".join(
                f"{n}. {m['name']} - PKR {m['shipping_fee']}" for n,m in enumerate(methods,1)), True
        return (
            original,
            "Shipping selected. Final COD quote pending. "
            "Agar quote nahi aya to Retry Shipping likhein.",
            True,
        )

    if state.get("status") == "address_selected":
        return (
            original,
            "Address already selected. COD shipping quote pending. "
            "Reply Cancel Checkout to start again.",
            True,
        )

    if state.get("status") in ("review", "awaiting_confirmation"):
        normalized = normalize(text)

        if normalized in (
            "confirm address",
            "address confirm",
            "confirm details",
            "details confirm",
            "yes correct",
        ):
            if state.get("address_confirmed"):
                return (
                    original,
                    "Address already confirmed. "
                    "Please check the pending confirmation or use Cancel Checkout.",
                    True,
                )

            updated = dict(original)
            new_state = dict(state)
            new_state["address_confirmed"] = True
            new_state["status"] = "awaiting_confirmation"
            updated["in_chat_checkout_v1"] = new_state

            return (
                updated,
                "Address details confirmed. "
                "Approve saving this address to continue. "
                "No order has been placed.",
                True,
            )

        return (
            original,
            "Address review pending. "
            "Reply Confirm Address or Cancel Checkout. "
            "To change details, cancel and restart checkout.",
            True,
        )

    field = next_missing_field(original)

    if field is None:
        return (
            original,
            "Delivery details collect ho chuki hain. "
            "Ab shipping aur COD total verify karna hai.",
            True,
        )

    if not valid_detail(field, text):
        return (
            original,
            "Ye detail valid nahi lag rahi. "
            + QUESTIONS[field],
            True,
        )

    updated = update_checkout(original, **{field: text})
    next_field = next_missing_field(updated)

    if next_field is not None:
        return updated, QUESTIONS[next_field], True

    state = dict(get_checkout(updated))
    details = dict(state["details"])
    state["status"] = "review"

    updated = dict(updated)
    updated["in_chat_checkout_v1"] = state

    summary = (
        "DELIVERY ADDRESS REVIEW\n"
        f"Name: {details['recipient_name']}\n"
        f"Phone: {details['phone_number']}\n"
        f"Address: {details['address_line_1']}\n"
        f"City: {details['city']}\n"
        f"Province: {details['province']}\n"
        "Country: Pakistan\n"
        "Payment: Cash on Delivery\n\n"
        "Reply Confirm Address to approve these details. "
        "No order has been placed."
    )

    return updated, summary, True
