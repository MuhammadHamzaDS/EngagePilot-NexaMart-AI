import secrets
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier

from django.contrib.auth import get_user_model
from django.db import close_old_connections
from django.test import TransactionTestCase
from django.utils import timezone

from apps.engagepilot_integration.models import (
    WhatsAppCustomerLink,
    WhatsAppEmailChallenge,
)
from apps.whatsapp_flows.flow_sessions import (
    create_flow_session,
    token_digest,
)
from apps.whatsapp_flows.models import WhatsAppFlowSession
from apps.whatsapp_flows.registration_service import (
    complete_flow_registration,
)


User = get_user_model()


class ConcurrentRegistrationTests(TransactionTestCase):

    def test_same_token_parallel_registration(self):
        suffix = secrets.token_hex(6)
        email = f"concurrent-{suffix}@example.com"
        phone_id = "1501491723038902"
        wa_id = "999123456789"

        token = create_flow_session(phone_id, wa_id)

        session = WhatsAppFlowSession.objects.get(
            token_digest=token_digest(token)
        )

        WhatsAppEmailChallenge.objects.create(
            phone_number_id=phone_id,
            wa_id=wa_id,
            flow_session=session,
            mode="REGISTER",
            full_name="Concurrent Test Customer",
            email=email,
            otp_digest="test-only",
            expires_at=timezone.now() + timedelta(minutes=5),
            verified_at=timezone.now(),
        )

        password = "Safe-Test-" + secrets.token_urlsafe(20)
        barrier = Barrier(2)

        def register():
            close_old_connections()
            try:
                barrier.wait(timeout=10)

                return complete_flow_registration(
                    flow_token=token,
                    password=password,
                    confirm_password=password,
                )
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [
                executor.submit(register)
                for _ in range(2)
            ]
            results = [f.result(timeout=30) for f in futures]

        successes = sum(
            1 for result in results
            if result["ok"]
        )

        self.assertEqual(successes, 1, results)

        self.assertEqual(
            User.objects.filter(email=email).count(),
            1,
        )

        self.assertEqual(
            WhatsAppCustomerLink.objects.filter(
                phone_number_id=phone_id,
                wa_id=wa_id,
            ).count(),
            1,
        )

        session.refresh_from_db()
        self.assertTrue(session.is_used)

        print("PASS: Only one concurrent registration succeeded")
        print("PASS: Only one customer account exists")
        print("PASS: Only one WhatsApp identity link exists")
        print("PASS: Flow token consumed")
