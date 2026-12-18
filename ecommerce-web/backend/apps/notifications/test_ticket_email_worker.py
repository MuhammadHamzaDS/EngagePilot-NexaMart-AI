
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.core import mail

from apps.notifications.models import TicketEmailJob
from apps.notifications.management.commands.run_ticket_email_worker import (
    claim_job,
    deliver_job,
)


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend"
)
class TicketEmailWorkerTests(TestCase):

    def test_email_worker_sends_queued_job(self):
        job = TicketEmailJob.objects.create(
            event_key="test-ticket-created-001",
            recipient_email="customer@example.com",
            subject="NexaMart Complaint Registered",
            message="Complaint ID: TEST-001\nStatus: OPEN",
        )

        job_id = claim_job()
        self.assertEqual(job_id, job.pk)

        deliver_job(job_id)

        job.refresh_from_db()

        self.assertEqual(job.status, TicketEmailJob.Status.SENT)
        self.assertEqual(job.attempts, 1)
        self.assertIsNotNone(job.sent_at)

        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("TEST-001", mail.outbox[0].body)

        print("PASS: Email job claimed")
        print("PASS: Fake email sent")
        print("PASS: Status updated to SENT")
        print("PASS: No real customer email sent")

    def test_email_failure_is_queued_for_retry(self):
        job = TicketEmailJob.objects.create(
            event_key="test-ticket-failure-001",
            recipient_email="customer@example.com",
            subject="NexaMart Complaint Update",
            message="Ticket status changed.",
        )

        job_id = claim_job()

        with patch(
            "apps.notifications.management.commands."
            "run_ticket_email_worker.send_mail",
            side_effect=ConnectionError("Fake SMTP failure"),
        ):
            deliver_job(job_id)

        job.refresh_from_db()

        self.assertEqual(
            job.status,
            TicketEmailJob.Status.PENDING,
        )
        self.assertEqual(job.attempts, 1)
        self.assertEqual(job.last_error, "ConnectionError")

        print("PASS: SMTP failure handled")
        print("PASS: Email queued for retry")
