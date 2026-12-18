
import secrets
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TransactionTestCase
from django.utils import timezone

from apps.engagepilot_integration.models import (
    WhatsAppEmailChallenge,
    WhatsAppCustomerLink,
)
from apps.engagepilot_integration import whatsapp_signup_views as views

User = get_user_model()


class WhatsAppPasswordlessTests(TransactionTestCase):

    def test_otp_creates_passwordless_account(self):
        suffix = secrets.token_hex(6)
        phone_id = "1501491723038902"
        wa_id = "999" + str(secrets.randbelow(10**10)).zfill(10)
        email = f"wa-passwordless-{suffix}@example.com"
        code = "123456"

        challenge = WhatsAppEmailChallenge.objects.create(
            phone_number_id=phone_id,
            wa_id=wa_id,
            mode="REGISTER",
            full_name="NexaMart Test Customer",
            email=email,
            otp_digest="",
            expires_at=timezone.now() + timedelta(minutes=5),
        )

        challenge.otp_digest = views._digest(
            challenge.pk, email, "REGISTER", code
        )
        challenge.save(update_fields=["otp_digest"])

        request = SimpleNamespace(data={"code": code})

        with patch.object(
            views, "_sender", return_value=(phone_id, wa_id)
        ):
            response = views.WhatsAppSignupVerify().post(request)

        self.assertEqual(response.status_code, 200, response.data)
        self.assertTrue(response.data.get("linked"), response.data)

        user = User.objects.get(email=email)
        self.assertFalse(user.has_usable_password())

        self.assertTrue(
            WhatsAppCustomerLink.objects.filter(
                phone_number_id=phone_id,
                wa_id=wa_id,
                customer=user,
            ).exists()
        )

        self.assertFalse(
            WhatsAppEmailChallenge.objects.filter(
                pk=challenge.pk
            ).exists()
        )

        print("PASS: OTP verified")
        print("PASS: Customer account created")
        print("PASS: Password login disabled")
        print("PASS: WhatsApp number linked")
        print("PASS: Shopping activation response")
