
import os

from django.db.models import Q

DEMO_SOURCE = "NexaMart FYP Demo - Illustrative measurements"


def demo_enabled():
    return os.environ.get("NEXAMART_SIZE_DEMO") == "1"


def chart_filter(prefix=""):
    condition = Q(**{
        prefix + "is_verified": True,
    })

    if demo_enabled():
        condition |= Q(**{
            prefix + "source": DEMO_SOURCE,
        })

    return condition


def chart_allowed(chart):
    return (
        chart.is_verified
        or (
            demo_enabled()
            and getattr(chart, "source", "") == DEMO_SOURCE
        )
    )
