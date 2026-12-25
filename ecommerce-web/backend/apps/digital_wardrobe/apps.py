from django.apps import AppConfig


class DigitalWardrobeConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.digital_wardrobe"
    verbose_name = "Digital Wardrobe"


    def ready(self):
        from . import signals
