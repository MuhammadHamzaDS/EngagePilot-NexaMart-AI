
import logging

from django.db import transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver

from .models import WardrobeItem
from .storage import private_storage


logger = logging.getLogger(__name__)


def remove_private_file(name):

    if not name:
        return

    try:

        if not WardrobeItem.objects.filter(
            image=name
        ).exists():

            private_storage.delete(name)

    except Exception:

        logger.exception(
            "Wardrobe image cleanup failed."
        )


def schedule_private_delete(name):

    if name:

        transaction.on_commit(
            lambda: remove_private_file(name),
            robust=True,
        )


@receiver(
    post_delete,
    sender=WardrobeItem,
    dispatch_uid="digital_wardrobe_image_cleanup",
)
def wardrobe_item_deleted(
    sender,
    instance,
    **kwargs,
):

    if instance.image:
        schedule_private_delete(
            instance.image.name
        )
