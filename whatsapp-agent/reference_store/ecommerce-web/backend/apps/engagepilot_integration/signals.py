"""Register order confirmations only when the checkout DB transaction commits."""
from django.db import transaction
from django.db.models.signals import post_save
from django.dispatch import receiver
from apps.orders.models import Order


@receiver(post_save, sender=Order, dispatch_uid="engagepilot_whatsapp_order_created")
def queue_order_whatsapp_confirmation(sender, instance, created, **kwargs):
    if created:
        order_id = instance.pk
        from .whatsapp_notifications import enqueue_order_confirmations
        def notify_after_commit():
            import logging
            try:
                enqueue_order_confirmations(order_id)
            except Exception:
                logging.getLogger(__name__).exception("WhatsApp order outbox enqueue failed")
        transaction.on_commit(notify_after_commit)

from . import lifecycle  # register distinct opt-in lifecycle receivers
