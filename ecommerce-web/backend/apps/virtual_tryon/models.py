from uuid import uuid4

from django.conf import settings
from django.db import models, transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver

from apps.digital_wardrobe.storage import private_storage


def look_path(instance, name):
    return f"tryon/{instance.owner_id}/{uuid4().hex}.{instance.format}"


class SavedTryOn(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    # Snapshot retains the look even if the product is removed.
    product_id = models.PositiveBigIntegerField()
    product_name = models.CharField(max_length=512)
    product_slug = models.CharField(max_length=512)
    in_wardrobe = models.BooleanField(default=False)
    digest = models.CharField(max_length=64)
    format = models.CharField(max_length=4)
    image = models.ImageField(storage=private_storage, upload_to=look_path, max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["owner", "-created_at"])]
        constraints = [models.UniqueConstraint(
            fields=["owner", "product_id", "digest"], name="unique_tryon_owner_product_image"
        )]


@receiver(post_delete, sender=SavedTryOn, dispatch_uid="private_tryon_cleanup")
def cleanup(sender, instance, using, **kwargs):
    if instance.image:
        name = instance.image.name
        transaction.on_commit(lambda: instance.image.storage.delete(name), using=using, robust=True)


class TryOnDailyUsage(models.Model):
    day = models.DateField()

    scope = models.CharField(
        max_length=100
    )

    used = models.PositiveIntegerField(
        default=0
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["day", "scope"],
                name="tryon_daily_scope_unique",
            )
        ]


class TryOnPolicy(models.Model):

    enabled = models.BooleanField(
        default=True
    )

    site_limit = models.PositiveIntegerField(
        default=10
    )

    user_limit = models.PositiveIntegerField(
        default=2
    )

    low_balance = models.PositiveIntegerField(
        default=15
    )


class TryOnEvent(models.Model):

    day = models.DateField(
        db_index=True
    )

    customer = models.CharField(
        max_length=100
    )

    outcome = models.CharField(
        max_length=16
    )

    created = models.DateTimeField(
        auto_now_add=True
    )
