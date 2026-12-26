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


from .models import TryOnPolicy, TryOnEvent


def policy():
    return TryOnPolicy.objects.filter(
        pk=1
    ).first() or TryOnPolicy(
        pk=1,
        site_limit=int(
            os.getenv("TRYON_SITE_DAILY", "10")
        ),
        user_limit=int(
            os.getenv("TRYON_USER_DAILY", "2")
        ),
    )


def limits(uid):
    p = policy()

    return [
        (
            "site",
            p.site_limit if p.enabled else 0,
        ),
        (
            f"user:{uid}",
            p.user_limit,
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

    return ids, day


def limited_generate(uid, provider, *images):

    if not policy().enabled:
        raise TryOnError(
            "Try-On temporarily paused.",
            503,
            0,
        )

    with transaction.atomic():

        ids, day = reserve(uid)

        event = TryOnEvent.objects.create(
            day=day,
            customer=str(uid),
            outcome="pending",
        )

    try:
        output = provider(*images)

    except Exception as exc:

        refund = (
            isinstance(exc, TryOnError)
            and (
                exc.wait == 0
                or exc.status == 429
            )
        )

        with transaction.atomic():

            if refund:
                TryOnDailyUsage.objects.filter(
                    pk__in=ids,
                    used__gt=0,
                ).update(
                    used=F("used") - 1
                )

            event.outcome = (
                "failed" if refund else "unknown"
            )

            event.save(
                update_fields=["outcome"]
            )

        raise

    event.outcome = "completed"

    event.save(
        update_fields=["outcome"]
    )

    return output
