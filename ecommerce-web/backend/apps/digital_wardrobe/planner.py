
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from rest_framework.exceptions import ValidationError

from .models import (
    WardrobeItem,
    SavedOutfit,
    SavedOutfitItem,
    OutfitPlan,
    WearHistory,
)


def validate_items(owner, item_ids):

    if not 2 <= len(item_ids) <= 12:
        raise ValidationError(
            "Select between 2 and 12 wardrobe items."
        )

    if len(item_ids) != len(set(item_ids)):
        raise ValidationError(
            "Duplicate wardrobe items are not allowed."
        )

    items = list(
        WardrobeItem.objects
        .select_for_update()
        .filter(
            owner=owner,
            pk__in=item_ids,
            is_archived=False,
        )
        .order_by("pk")
    )

    if len(items) != len(item_ids):
        raise ValidationError(
            "One or more wardrobe items are unavailable."
        )

    lookup = {
        item.pk: item
        for item in items
    }

    return [
        lookup[item_id]
        for item_id in item_ids
    ]


@transaction.atomic
def save_outfit(
    *,
    owner,
    name,
    item_ids,
    occasion="",
    notes="",
    is_favorite=False,
):

    items = validate_items(owner, item_ids)

    outfit = SavedOutfit.objects.create(
        owner=owner,
        name=name,
        occasion=occasion,
        notes=notes,
        is_favorite=is_favorite,
    )

    for index, item in enumerate(items):

        SavedOutfitItem.objects.create(
            outfit=outfit,
            item=item,
            display_order=index,
        )

    return outfit


@transaction.atomic
def schedule_outfit(
    *,
    owner,
    outfit_id,
    date,
    occasion="",
    notes="",
):

    if date < timezone.localdate():

        raise ValidationError(
            "Select today or a future date."
        )

    outfit = (
        SavedOutfit.objects
        .select_for_update()
        .filter(
            owner=owner,
            pk=outfit_id,
        )
        .first()
    )

    if not outfit:

        raise ValidationError(
            "Saved outfit not found."
        )

    items = list(
        outfit.items.filter(
            owner=owner,
        ).order_by("pk")
    )

    if (
        len(items) < 2
        or any(item.is_archived for item in items)
    ):

        raise ValidationError(
            "This outfit contains missing or archived items."
        )

    if OutfitPlan.objects.filter(
        owner=owner,
        outfit=outfit,
        date=date,
    ).exists():

        raise ValidationError(
            "This outfit is already planned for that date."
        )

    return OutfitPlan.objects.create(
        owner=owner,
        outfit=outfit,
        date=date,
        occasion=occasion or outfit.occasion,
        notes=notes,
    )


def weekly_calendar(
    *,
    owner,
    date=None,
):

    date = date or timezone.localdate()

    monday = date - timedelta(
        days=date.weekday()
    )

    sunday = monday + timedelta(days=6)

    plans = (
        OutfitPlan.objects
        .filter(
            owner=owner,
            outfit__owner=owner,
            date__range=(monday, sunday),
        )
        .select_related("outfit")
        .prefetch_related("outfit__items")
        .order_by("date", "id")
    )

    days = []

    for offset in range(7):

        current = monday + timedelta(
            days=offset
        )

        day_plans = []

        for plan in plans:

            if plan.date != current:
                continue

            items = [
                item
                for item in plan.outfit.items.all()
                if item.owner_id == owner.pk
            ]

            unavailable = [
                item.name
                for item in items
                if not item.available_for_outfit
            ]

            day_plans.append({
                "id": plan.pk,
                "outfit_id": plan.outfit_id,
                "name": plan.outfit.name,
                "occasion": plan.occasion,
                "notes": plan.notes,
                "item_count": len(items),
                "available_now": (
                    len(items) >= 2
                    and not unavailable
                ),
                "unavailable_items": unavailable,
                "items": [
                    {
                        "id": item.pk,
                        "name": item.name,
                        "category": item.category,
                        "color_hex": item.color_hex,
                        "has_image": bool(item.image),
                        "image_endpoint": (
                            f"/digital-wardrobe/items/"
                            f"{item.pk}/image/"
                            if item.image
                            else None
                        ),
                    }
                    for item in items
                ],
            })

        days.append({
            "date": current.isoformat(),
            "day": current.strftime("%A"),
            "is_today": (
                current == timezone.localdate()
            ),
            "plans": day_plans,
        })

    return {
        "week_start": monday.isoformat(),
        "week_end": sunday.isoformat(),
        "total_plans": len(plans),
        "planned_days": sum(
            bool(day["plans"])
            for day in days
        ),
        "days": days,
    }


@transaction.atomic
def mark_outfit_worn(
    *,
    owner,
    outfit_id,
    worn_on=None,
    occasion="",
    mark_laundry=True,
):

    day = worn_on or timezone.localdate()

    if day > timezone.localdate():

        raise ValidationError(
            "Cannot record a future wear date."
        )

    outfit = (
        SavedOutfit.objects
        .select_for_update()
        .filter(
            pk=outfit_id,
            owner=owner,
        )
        .first()
    )

    if not outfit:

        raise ValidationError(
            "Saved outfit not found."
        )

    ids = list(
        outfit.items.values_list(
            "pk",
            flat=True,
        )
    )

    items = validate_items(
        owner,
        ids,
    )

    created = 0
    existing = 0
    laundry_updated = 0

    for item in items:

        already = WearHistory.objects.filter(
            owner=owner,
            item=item,
            worn_on=day,
        ).exists()

        if already:
            existing += 1
            continue

        if (
            day == timezone.localdate()
            and item.laundry_status in (
                "WASHING",
                "DRYING",
            )
        ):

            raise ValidationError(
                f"{item.name} is currently unavailable."
            )

        WearHistory.objects.create(
            owner=owner,
            item=item,
            outfit=outfit,
            worn_on=day,
            occasion=occasion or outfit.occasion,
        )

        created += 1

        if (
            mark_laundry
            and day == timezone.localdate()
            and item.laundry_status == "CLEAN"
        ):

            item.laundry_status = "WORN"

            item.save(
                update_fields=[
                    "laundry_status",
                    "updated_at",
                ]
            )

            laundry_updated += 1

    return {
        "success": True,
        "outfit_id": outfit.pk,
        "worn_on": day.isoformat(),
        "records_created": created,
        "already_recorded": existing,
        "laundry_updated": laundry_updated,
    }
