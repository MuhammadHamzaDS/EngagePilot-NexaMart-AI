"""Trusted Django saved-address selection helpers."""

MAX_ADDRESSES = 20


def normalize(text):
    return " ".join(str(text or "").casefold().split())


def prepare_choices(response):
    if not isinstance(response, dict):
        raise ValueError("Invalid Django response.")

    addresses = response.get("addresses")

    if not isinstance(addresses, list):
        raise ValueError("Address list is missing.")

    choices = []
    seen = set()

    for item in addresses[:MAX_ADDRESSES]:
        if not isinstance(item, dict):
            continue

        raw_id = item.get("id")

        if (
            isinstance(raw_id, bool)
            or not str(raw_id).isdecimal()
        ):
            continue

        address_id = int(raw_id)

        if address_id in seen:
            continue

        seen.add(address_id)

        choices.append({
            "id": address_id,
            "recipient_name": str(item.get("recipient_name") or ""),
            "address_line_1": str(item.get("address_line_1") or ""),
            "city": str(item.get("city") or ""),
            "province": str(item.get("province") or ""),
            "is_default": item.get("is_default") is True,
        })

    return choices


def format_choices(choices):
    lines = ["SELECT DELIVERY ADDRESS", ""]

    if not choices:
        lines.append("Aapka koi saved address nahi mila.")
    else:
        for number, address in enumerate(choices, 1):
            default = " (Default)" if address["is_default"] else ""

            lines.append(
                f"{number}. {address['recipient_name']}{default}"
            )

            location = ", ".join(
                value for value in (
                    address["address_line_1"],
                    address["city"],
                    address["province"],
                )
                if value
            )

            lines.append(location)
            lines.append("")

    lines.append("Add New Address")
    lines.append("")
    lines.append(
        "Reply with 1, 2, default address, or Add New Address."
    )

    return "\n".join(lines)


def select_choice(choices, message):
    text = normalize(message)

    if text in {
        "add new address",
        "new address",
        "naya address",
        "naya address add karo",
        "new",
    }:
        return "new"

    if text in {
        "default",
        "default address",
        "mera default address",
    }:
        for item in choices:
            if item["is_default"]:
                return item["id"]
        return None

    # Support "1", "address 1", "1 wala", etc.
    value = text

    if value.startswith("address "):
        value = value[len("address "):]

    if value.endswith(" wala address"):
        value = value[:-len(" wala address")]
    elif value.endswith(" wala"):
        value = value[:-len(" wala")]

    value = value.strip()

    if not value.isdecimal():
        return None

    number = int(value)

    if 1 <= number <= len(choices):
        return choices[number - 1]["id"]

    return None
