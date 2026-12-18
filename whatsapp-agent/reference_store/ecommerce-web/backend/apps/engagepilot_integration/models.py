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

# V3: pending registration/linking (no User is created before OTP + password).
from .whatsapp_signup_models import WhatsAppEmailChallenge  # noqa: E402,F401
