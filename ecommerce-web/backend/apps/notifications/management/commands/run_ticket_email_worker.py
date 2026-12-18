
import time
import logging
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.core.mail import get_connection, send_mail
from django.db import transaction, close_old_connections
from django.utils import timezone

from apps.notifications.models import TicketEmailJob

logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 5
LEASE_SECONDS = 600


def claim_job():
    now = timezone.now()

    with transaction.atomic():
        # NEXAMART_FUTURE_EMAIL_ONLY_V1
        # Never claim jobs created before the activation cutoff.
        from django.conf import settings
        from django.utils.dateparse import parse_datetime

        cutoff_raw = getattr(
            settings,
            "NEXAMART_EMAIL_WORKER_CUTOFF",
            "",
        )

        cutoff = parse_datetime(str(cutoff_raw))

        if cutoff is None or timezone.is_naive(cutoff):
            # Fail closed: no emails until cutoff is configured.
            return None

        job = (
            TicketEmailJob.objects
            .select_for_update(skip_locked=True)
            .filter(
                created_at__gte=cutoff,
                # NEXAMART_EMAIL_DUPLICATE_SEND_PROTECTION
                # Interrupted SENDING jobs require manual review.
                # Do not resend when SMTP acceptance is uncertain.
                status=TicketEmailJob.Status.PENDING,
                next_attempt_at__lte=now,
                attempts__lt=MAX_ATTEMPTS,
            )
            .order_by("next_attempt_at", "pk")
            .first()
        )

        if job is None:
            return None

        job.status = TicketEmailJob.Status.SENDING
        job.attempts += 1
        job.next_attempt_at = now + timedelta(
            seconds=LEASE_SECONDS
        )

        job.save(update_fields=[
            "status",
            "attempts",
            "next_attempt_at",
        ])

        return job.pk


def deliver_job(job_id):
    job = TicketEmailJob.objects.get(pk=job_id)

    try:
        connection = get_connection(timeout=20)

        result = send_mail(
            subject=job.subject,
            message=job.message,
            from_email=None,
            recipient_list=[job.recipient_email],
            fail_silently=False,
            connection=connection,
        )

        if result != 1:
            raise RuntimeError("SMTP did not accept message")

    except Exception as exc:
        with transaction.atomic():
            locked = (
                TicketEmailJob.objects
                .select_for_update()
                .get(pk=job_id)
            )

            if locked.status != TicketEmailJob.Status.SENDING:
                return

            if locked.attempts >= MAX_ATTEMPTS:
                locked.status = TicketEmailJob.Status.FAILED
            else:
                locked.status = TicketEmailJob.Status.PENDING

            delay = min(3600, 60 * (2 ** (locked.attempts - 1)))

            locked.next_attempt_at = (
                timezone.now() + timedelta(seconds=delay)
            )

            # Do not store credentials or SMTP exception details.
            locked.last_error = type(exc).__name__
            locked.save(update_fields=[
                "status",
                "next_attempt_at",
                "last_error",
            ])

        logger.warning("Ticket email attempt failed: job %s", job_id)
        return

    with transaction.atomic():
        locked = (
            TicketEmailJob.objects
            .select_for_update()
            .get(pk=job_id)
        )

        if locked.status != TicketEmailJob.Status.SENDING:
            return

        locked.status = TicketEmailJob.Status.SENT
        locked.sent_at = timezone.now()
        locked.last_error = ""

        locked.save(update_fields=[
            "status",
            "sent_at",
            "last_error",
        ])

    logger.info("Ticket email accepted by SMTP: job %s", job_id)


class Command(BaseCommand):
    help = "Send queued NexaMart ticket emails with retries."

    def add_arguments(self, parser):
        parser.add_argument(
            "--once",
            action="store_true",
            help="Process available email jobs, then exit.",
        )

    def handle(self, *args, **options):
        self.stdout.write("NexaMart Ticket Email Worker ready")

        while True:
            close_old_connections()

            try:
                job_id = claim_job()

                if job_id is not None:
                    deliver_job(job_id)
                    continue

            except Exception:
                logger.exception("Email queue worker error")

            finally:
                close_old_connections()

            if options["once"]:
                break

            try:
                time.sleep(5)
            except KeyboardInterrupt:
                self.stdout.write("Email Worker stopped")
                break
