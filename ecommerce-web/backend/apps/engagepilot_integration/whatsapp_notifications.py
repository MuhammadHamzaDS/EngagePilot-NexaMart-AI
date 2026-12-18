"""Transactional order-confirmation outbox.

The business user must explicitly opt in to notifications during account linking.
Use a Meta-approved utility template, never an unsolicited free-form message.
"""
import json
import logging
from datetime import timedelta
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from .models import WhatsAppCustomerLink, WhatsAppOrderNotification

logger = logging.getLogger(__name__)


def enqueue_order_confirmations(order_id: int):
    if not getattr(settings, "ENGAGEPILOT_WHATSAPP_NOTIFY_ENABLED", False):
        return
    from apps.orders.models import Order
    order = Order.objects.filter(pk=order_id).select_related("customer").first()
    if order is None:
        return
    links = WhatsAppCustomerLink.objects.filter(customer_id=order.customer_id, notifications_opt_in=True)
    for link in links:
        item, _ = WhatsAppOrderNotification.objects.get_or_create(order=order, link=link)
        try:
            deliver_order_notification(item.pk)
        except Exception:
            # Delivery failures should never roll back a successfully committed purchase.
            logger.exception("WhatsApp order notification failed for outbox ID %s", item.pk)


def deliver_order_notification(item_id: int) -> bool:
    if not getattr(settings, "ENGAGEPILOT_WHATSAPP_NOTIFY_ENABLED", False):
        return False
    with transaction.atomic():
        event = (WhatsAppOrderNotification.objects.select_for_update()
                 .select_related("order", "link").filter(pk=item_id).first())
        if event is None or event.status == "submitted" or not event.link.notifications_opt_in:
            return False
        if event.next_attempt_at > timezone.now():
            return False
        token = getattr(settings, "ENGAGEPILOT_API_TOKEN", "")
        connection_id = getattr(settings, "ENGAGEPILOT_CONNECTION_ID", "")
        agent_url = getattr(settings, "ENGAGEPILOT_AGENT_SERVICE_URL", "")
        if not token or not connection_id or not agent_url:
            return False
        endpoint = f"{agent_url.rstrip('/')}/api/v1/whatsapp/orders/notify"
        data = json.dumps({"to": event.link.wa_id, "order_number": event.order.order_number}).encode()
        request = Request(endpoint, data=data, method="POST", headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}",
            "X-EngagePilot-Connection-ID": connection_id,
        })
        event.attempts += 1
        try:
            with urlopen(request, timeout=8) as response:
                body = json.load(response)
            if response.status != 200 or body.get("accepted") is not True:
                raise ValueError("Agent did not accept notification")
            event.status = "submitted"
            event.sent_at = timezone.now()
            event.error = ""
        except (HTTPError, URLError, TimeoutError, ValueError, OSError) as exc:
            # Store only the error class: transport exceptions may contain sensitive URLs.
            event.status = "pending"
            event.error = type(exc).__name__
            event.next_attempt_at = timezone.now() + timedelta(minutes=min(120, 2 ** min(event.attempts, 7)))
            event.save(update_fields=["attempts", "status", "error", "next_attempt_at"])
            return False
        event.save(update_fields=["attempts", "status", "sent_at", "error"])
        return True
