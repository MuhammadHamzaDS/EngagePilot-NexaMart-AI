"""Short-lived, hashed email challenges tied to a trusted Meta WhatsApp sender.

Never store a raw OTP, password, setup token, or an unverified user.
"""
from django.db import models
from django.utils import timezone


class WhatsAppEmailChallenge(models.Model):
    class Mode(models.TextChoices):
        REGISTER = "REGISTER", "Register a new customer"
        LINK = "LINK", "Link an existing customer"

    phone_number_id = models.CharField(max_length=64)
    wa_id = models.CharField(max_length=32)
    mode = models.CharField(max_length=10, choices=Mode.choices)
    full_name = models.CharField(max_length=150, blank=True)
    city = models.CharField(max_length=100, blank=True, default="")
    email = models.EmailField()
    otp_digest = models.CharField(max_length=64)
    expires_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(default=timezone.now)
    verified_at = models.DateTimeField(null=True, blank=True)
    setup_digest = models.CharField(max_length=64, blank=True)
    setup_expires_at = models.DateTimeField(null=True, blank=True)

    flow_session = models.ForeignKey(
        "whatsapp_flows.WhatsAppFlowSession",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="email_challenges",
    )

    class Meta:
        constraints = [models.UniqueConstraint(fields=("phone_number_id", "wa_id"), name="uq_ep_wa_signup_sender")]
        indexes = [models.Index(fields=("email", "created_at"), name="ep_wa_email_created_idx")]
