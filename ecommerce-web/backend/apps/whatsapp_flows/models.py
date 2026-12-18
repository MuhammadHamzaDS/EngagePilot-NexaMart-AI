from django.db import models
from django.utils import timezone


class WhatsAppFlowSession(models.Model):
    token_digest = models.CharField(
        max_length=64,
        unique=True,
    )

    phone_number_id = models.CharField(
        max_length=64,
    )

    wa_id = models.CharField(
        max_length=32,
    )

    created_at = models.DateTimeField(
        default=timezone.now,
    )

    expires_at = models.DateTimeField()

    is_used = models.BooleanField(
        default=False,
    )

    class Meta:
        indexes = [
            models.Index(
                fields=["expires_at"],
                name="wa_flow_expiry_idx",
            )
        ]

    def __str__(self):
        return f"WhatsApp Flow Session {self.pk}"
