import os

from datetime import timedelta
from datetime import timezone as tz

from django.db import transaction
from django.db.models import F
from django.utils import timezone

from .models import TryOnDailyUsage
from .services import TryOnError


def today():
    return timezone.now().astimezone(
        tz(timedelta(hours=5))
    ).date()


def limits(uid):
    return [
        (
            "site",
            int(os.getenv("TRYON_SITE_DAILY", "10")),
        ),
        (
            f"user:{uid}",
            int(os.getenv("TRYON_USER_DAILY", "2")),
        ),
    ]


def usage(uid):
    day = today()
    site, user = limits(uid)

    counts = dict(
        TryOnDailyUsage.objects.filter(
            day=day,
            scope__in=[site[0], user[0]],
        ).values_list("scope", "used")
    )

    used = counts.get(user[0], 0)

    return {
        "limit": user[1],
        "used": used,
        "remaining": max(
            0,
            min(
                user[1] - used,
                site[1] - counts.get("site", 0),
            ),
        ),
        "reset": "00:00 PKT",
    }


@transaction.atomic
def reserve(uid):
    day = today()
    ids = []

    for scope, cap in limits(uid):

        row, _ = TryOnDailyUsage.objects.get_or_create(
            day=day,
            scope=scope,
        )

        updated = TryOnDailyUsage.objects.filter(
            pk=row.pk,
            used__lt=cap,
        ).update(
            used=F("used") + 1
        )

        if not updated:
            who = "Store" if scope == "site" else "Your"

            raise TryOnError(
                who + " daily try-on limit reached. "
                "Resets at midnight Pakistan time.",
                429,
                0,
            )

        ids.append(row.pk)

    return ids


def limited_generate(uid, provider, *images):

    ids = reserve(uid)

    try:
        return provider(*images)

    except TryOnError as exc:

        if exc.wait == 0 or exc.status == 429:

            TryOnDailyUsage.objects.filter(
                pk__in=ids,
                used__gt=0,
            ).update(
                used=F("used") - 1
            )

        raise
