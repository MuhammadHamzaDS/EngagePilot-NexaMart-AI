import re
import unicodedata


def create_slug(value: str) -> str:
    """Convert text into a normalized URL-safe slug."""

    normalized_value = unicodedata.normalize("NFKD", value)
    ascii_value = normalized_value.encode(
        "ascii",
        "ignore",
    ).decode("ascii")

    slug = re.sub(
        r"[^a-zA-Z0-9]+",
        "-",
        ascii_value,
    ).strip("-").lower()

    if not slug:
        raise ValueError(
            "A valid slug could not be generated."
        )

    return slug[:160]