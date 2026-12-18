"""Secure WhatsApp account binding and durable commerce integration operations."""
from django.conf import settings
from django.db import models
from django.utils import timezone


class WhatsAppLinkCode(models.Model):
    customer = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="engagepilot_whatsapp_code")
    digest = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(default=timezone.now)
    notifications_opt_in = models.BooleanField(default=False)


class WhatsAppCustomerLink(models.Model):
    customer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="engagepilot_whatsapp_links")
    phone_number_id = models.CharField(max_length=64)
    wa_id = models.CharField(max_length=32)
    notifications_opt_in = models.BooleanField(default=False)
    linked_at = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["phone_number_id", "wa_id"], name="uq_ep_wa_sender")]


class AgentCheckoutReceipt(models.Model):
    """One successful checkout per customer and confirmed capability execution."""
    customer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    idempotency_key = models.CharField(max_length=160)
    order = models.ForeignKey("orders.Order", null=True, on_delete=models.PROTECT)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["customer", "idempotency_key"], name="uq_ep_agent_checkout")]


class WhatsAppOrderNotification(models.Model):
    """Outbox: never lose a confirmed order just because Meta is temporarily down."""
    order = models.ForeignKey("orders.Order", on_delete=models.CASCADE)
    link = models.ForeignKey(WhatsAppCustomerLink, on_delete=models.CASCADE)
    status = models.CharField(max_length=20, default="pending")
    attempts = models.PositiveSmallIntegerField(default=0)
    next_attempt_at = models.DateTimeField(default=timezone.now)
    error = models.CharField(max_length=240, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    sent_at = models.DateTimeField(null=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["order", "link"], name="uq_ep_wa_order_notice")]


class WhatsAppLifecycleEvent(models.Model):
    """Opt-in transition outbox for the separate WhatsApp agent."""
    order = models.ForeignKey('orders.Order', on_delete=models.CASCADE)
    link = models.ForeignKey(WhatsAppCustomerLink, on_delete=models.CASCADE)
    kind = models.CharField(max_length=20)
    value = models.CharField(max_length=30)
    created_at = models.DateTimeField(default=timezone.now)
    queued_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['order', 'link', 'kind', 'value'], name='uq_wa_lifecycle_transition')]

# NEXAMART_V3_MODELS
from .whatsapp_signup_models import WhatsAppEmailChallenge  # noqa: E402,F401

from .customer_profile_models import CustomerProfile  # noqa: E402,F401



# Durable complaint-status WhatsApp notification queue.
class WhatsAppTicketNotification(models.Model):

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        QUEUED = "QUEUED", "Queued"
        SENT = "SENT", "Sent"
        FAILED = "FAILED", "Failed"

    event_key = models.CharField(
        max_length=200,
        unique=True,
    )

    ticket = models.ForeignKey(
        "tickets.Ticket",
        on_delete=models.CASCADE,
        related_name="whatsapp_notifications",
    )

    link = models.ForeignKey(
        "engagepilot_integration.WhatsAppCustomerLink",
        on_delete=models.CASCADE,
    )

    previous_status = models.CharField(max_length=30)
    new_status = models.CharField(max_length=30)

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )

    attempts = models.PositiveIntegerField(default=0)
    next_attempt_at = models.DateTimeField(
        default=timezone.now,
        db_index=True,
    )

    provider_message_id = models.CharField(
        max_length=255,
        blank=True,
    )

    last_error = models.CharField(
        max_length=100,
        blank=True,
    )

    created_at = models.DateTimeField(auto_now_add=True)
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at"]
        indexes = [
            models.Index(
                fields=["status", "next_attempt_at"],
                name="wa_ticket_queue_idx",
            ),
        ]

    def __str__(self):
        return f"{self.event_key} ({self.status})"
