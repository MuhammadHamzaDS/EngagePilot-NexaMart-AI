from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TransactionTestCase

from apps.whatsapp_flows.flow_sessions import (
    create_flow_session,
    token_digest,
)
from apps.whatsapp_flows.models import WhatsAppFlowSession
from apps.whatsapp_flows.registration_service import (
    start_flow_registration,
    verify_flow_email_otp,
    complete_flow_registration,
)
from apps.engagepilot_integration.models import (
    WhatsAppCustomerLink,
    WhatsAppEmailChallenge,
)


class FullRegistrationTests(TransactionTestCase):

    def test_complete_registration(self):
        phone_id = "1501491723038902"
        wa_id = "999876543210"
        email = "flow-e2e-test@example.com"
        password = "SafeTestPassword-2026!"

        token = create_flow_session(phone_id, wa_id)

        session = WhatsAppFlowSession.objects.get(
            token_digest=token_digest(token)
        )

        with (
            patch(
                "apps.whatsapp_flows.registration_service.send_mail",
                return_value=1,
            ) as mail_mock,
            patch(
                "apps.whatsapp_flows.registration_service.secrets.randbelow",
                return_value=123456,
            ),
        ):
            start = start_flow_registration(
                session=session,
                full_name="NexaMart Test Customer",
                email=email,
                city="Sahiwal",
            )

        self.assertTrue(start["ok"], start)
        mail_mock.assert_called_once()
        print("PASS: Registration challenge created")

        challenge = WhatsAppEmailChallenge.objects.get(
            flow_session=session
        )
        self.assertEqual(challenge.email, email)

        verified = verify_flow_email_otp(
            session=session,
            code="123456",
        )

        self.assertTrue(verified["ok"], verified)
        print("PASS: Email OTP verified")

        completed = complete_flow_registration(
            flow_token=token,
            password=password,
            confirm_password=password,
        )

        self.assertTrue(completed["ok"], completed)
        print("PASS: Customer account created")

        User = get_user_model()
        customer = User.objects.get(email=email)

        self.assertTrue(customer.check_password(password))
        print("PASS: Password securely hashed")

        self.assertTrue(
            WhatsAppCustomerLink.objects.filter(
                phone_number_id=phone_id,
                wa_id=wa_id,
                customer=customer,
            ).exists()
        )
        print("PASS: WhatsApp identity linked")

        session.refresh_from_db()
        self.assertTrue(session.is_used)
        print("PASS: Flow token consumed")

        second = complete_flow_registration(
            flow_token=token,
            password=password,
            confirm_password=password,
        )

        self.assertFalse(second["ok"])
        print("PASS: Duplicate registration blocked")
