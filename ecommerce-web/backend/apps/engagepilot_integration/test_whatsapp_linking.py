"""Django+PostgreSQL integration tests for the WhatsApp account link boundary."""
from uuid import uuid4
from django.test import override_settings
from django.urls import reverse
from rest_framework.test import APITestCase
from apps.accounts.models import User


class WhatsAppLinkingTests(APITestCase):
    def setUp(self):
        self.customer = User.objects.create_user(
            username="wa-customer", email="wa-customer@example.test", password="ExamplePass123!",
        )
        self.connection_id = str(uuid4())
        self.phone_number_id = "123456789001"
        self.wa_id = "923001234567"
        self.override = override_settings(
            ENGAGEPILOT_API_TOKEN="test-internal-token",
            ENGAGEPILOT_CONNECTION_ID=self.connection_id,
        )
        self.override.enable()
        self.addCleanup(self.override.disable)

    def service_post(self, name, payload):
        return self.client.post(
            reverse(f"engagepilot_integration:{name}"), payload, format="json",
            HTTP_AUTHORIZATION="Bearer test-internal-token",
            HTTP_X_ENGAGEPILOT_CONNECTION_ID=self.connection_id,
        )

    def test_public_cannot_query_other_customer_link(self):
        result = self.client.post(reverse("engagepilot_integration:whatsapp-identity"), {
            "phone_number_id": self.phone_number_id, "wa_id": self.wa_id,
        }, format="json")
        self.assertEqual(result.status_code, 401)

    def test_link_code_is_one_time_and_service_authenticated(self):
        self.client.force_authenticate(user=self.customer)
        created = self.client.post(reverse("engagepilot_integration:whatsapp-link-code"),
                                   {"notifications_opt_in": True}, format="json")
        self.assertEqual(created.status_code, 200, created.data)
        code = created.data["code"]
        self.client.force_authenticate(user=None)
        parameters = {"phone_number_id": self.phone_number_id, "wa_id": self.wa_id, "code": code}
        linked = self.service_post("whatsapp-bind", parameters)
        self.assertEqual(linked.status_code, 200, linked.data)
        identity = self.service_post("whatsapp-identity", {
            "phone_number_id": self.phone_number_id, "wa_id": self.wa_id,
        })
        self.assertTrue(identity.data["linked"])
        self.assertEqual(identity.data["verified_customer_id"], f"customer:{self.customer.pk}")
        repeat = self.service_post("whatsapp-bind", parameters)
        self.assertEqual(repeat.status_code, 400)
