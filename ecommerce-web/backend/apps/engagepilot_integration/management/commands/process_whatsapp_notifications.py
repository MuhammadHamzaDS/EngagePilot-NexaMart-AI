"""Retry durable pending order notifications, e.g. Windows Task Scheduler every minute."""
from django.core.management.base import BaseCommand
from django.utils import timezone
from apps.engagepilot_integration.models import WhatsAppOrderNotification
from apps.engagepilot_integration.whatsapp_notifications import deliver_order_notification


class Command(BaseCommand):
    help = "Submit pending WhatsApp order templates through EngagePilot"

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=100)

    def handle(self, *args, **options):
        ids = list(WhatsAppOrderNotification.objects.filter(
            status="pending", next_attempt_at__lte=timezone.now(), attempts__lt=10,
        ).order_by("created_at").values_list("id", flat=True)[:max(1, min(options["limit"], 1000))])
        successes = sum(bool(deliver_order_notification(pk)) for pk in ids)
        self.stdout.write(f"Submitted {successes}/{len(ids)} pending WhatsApp order notifications")
