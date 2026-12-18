
import secrets
import time

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Lock
from unittest.mock import patch

from django.db import close_old_connections
from django.test import TransactionTestCase

from apps.whatsapp_flows.flow_sessions import (
    create_flow_session,
    token_digest,
)
from apps.whatsapp_flows.models import WhatsAppFlowSession
from apps.whatsapp_flows.registration_service import (
    start_flow_registration,
)


class ConcurrentOTPTests(TransactionTestCase):

    def test_simultaneous_otp_requests(self):
        suffix = secrets.token_hex(6)

        phone_id = "1501491723038902"
        wa_id = "999" + str(secrets.randbelow(10**10)).zfill(10)
        email = f"otp-concurrent-{suffix}@example.com"

        token = create_flow_session(phone_id, wa_id)

        session_id = WhatsAppFlowSession.objects.get(
            token_digest=token_digest(token)
        ).pk

        barrier = Barrier(2)
        mail_lock = Lock()
        sent_emails = []

        def fake_send_mail(*args, **kwargs):
            with mail_lock:
                sent_emails.append(1)

            time.sleep(0.25)
            return 1

        def worker():
            close_old_connections()

            try:
                session = WhatsAppFlowSession.objects.get(
                    pk=session_id
                )

                barrier.wait(timeout=10)

                return start_flow_registration(
                    session=session,
                    full_name="Concurrent OTP Customer",
                    email=email,
                    city="Sahiwal",
                )

            except Exception as exc:
                return {
                    "ok": False,
                    "exception_type": type(exc).__name__,
                }

            finally:
                close_old_connections()

        with patch(
            "apps.whatsapp_flows.registration_service.send_mail",
            side_effect=fake_send_mail,
        ):
            with ThreadPoolExecutor(max_workers=2) as pool:
                futures = [
                    pool.submit(worker)
                    for _ in range(2)
                ]
                results = [
                    future.result(timeout=20)
                    for future in futures
                ]

        successful = sum(
            result.get("ok") is True
            for result in results
        )

        print("OTP requests successful:", successful)
        print("Mock emails sent:", len(sent_emails))

        for result in results:
            if "exception_type" in result:
                print(
                    "Worker exception:",
                    result["exception_type"],
                )

        self.assertLessEqual(
            len(sent_emails),
            1,
            "SECURITY FINDING: Duplicate OTP emails sent",
        )

        self.assertLessEqual(
            successful,
            1,
            "SECURITY FINDING: Both OTP requests succeeded",
        )

        print(
            "PASS: Concurrent requests did not "
            "produce duplicate OTP emails"
        )
