
from pathlib import Path
from uuid import uuid4

from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.core.exceptions import ImproperlyConfigured
from django.utils.deconstruct import deconstructible


@deconstructible
class PrivateWardrobeStorage(FileSystemStorage):

    def __init__(self):

        location = Path(
            settings.WARDROBE_PRIVATE_ROOT
        ).resolve()

        media = Path(
            settings.MEDIA_ROOT
        ).resolve()

        if (
            location == media
            or media in location.parents
        ):
            raise ImproperlyConfigured(
                "Wardrobe storage must be outside public media."
            )

        super().__init__(
            location=str(location),
            file_permissions_mode=0o600,
            directory_permissions_mode=0o700,
        )

    def url(self, name):
        raise ValueError(
            "Wardrobe images require authenticated access."
        )


private_storage = PrivateWardrobeStorage()


def wardrobe_image_path(instance, filename):

    if not instance.owner_id:
        raise ValueError(
            "A wardrobe owner is required."
        )

    return (
        f"customers/{instance.owner_id}/"
        f"{uuid4().hex}.webp"
    )
