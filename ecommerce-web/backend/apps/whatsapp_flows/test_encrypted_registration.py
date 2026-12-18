import base64
import json
import secrets
from unittest.mock import patch

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from django.contrib.auth import get_user_model
from django.test import RequestFactory, TransactionTestCase

from apps.engagepilot_integration.models import WhatsAppCustomerLink, CustomerProfile
from apps.whatsapp_flows.flow_sessions import create_flow_session
from apps.whatsapp_flows.views import whatsapp_flow_endpoint


class EncryptedRegistrationTests(TransactionTestCase):

    def test_full_encrypted_registration(self):
        private_key = rsa.generate_private_key(
            public_exponent=65537,
            key_size=2048,
        )
        public_key = private_key.public_key()

        phone_id = "1501491723038902"
        wa_id = "999876543211"
        email = "encrypted-flow-test@example.com"
        password = "Secure-Test-Password-2026!"

        token = create_flow_session(phone_id, wa_id)
        factory = RequestFactory()

        def send_flow(action, data=None):
            aes_key = AESGCM.generate_key(bit_length=128)
            iv = secrets.token_bytes(16)

            payload = {
                "action": action,
                "flow_token": token,
            }

            if data is not None:
                payload["data"] = data

            ciphertext = AESGCM(aes_key).encrypt(
                iv,
                json.dumps(payload).encode(),
                None,
            )

            encrypted_key = public_key.encrypt(
                aes_key,
                padding.OAEP(
                    mgf=padding.MGF1(hashes.SHA256()),
                    algorithm=hashes.SHA256(),
                    label=None,
                ),
            )

            request = factory.post(
                "/api/whatsapp/flows/endpoint/",
                data=json.dumps({
                    "encrypted_aes_key": base64.b64encode(
                        encrypted_key
                    ).decode(),
                    "encrypted_flow_data": base64.b64encode(
                        ciphertext
                    ).decode(),
                    "initial_vector": base64.b64encode(
                        iv
                    ).decode(),
                }),
                content_type="application/json",
            )

            response = whatsapp_flow_endpoint(request)
            self.assertEqual(response.status_code, 200)

            flipped_iv = bytes(b ^ 255 for b in iv)

            decrypted = AESGCM(aes_key).decrypt(
                flipped_iv,
                base64.b64decode(response.content),
                None,
            )

            return json.loads(decrypted.decode())

        with patch(
            "apps.whatsapp_flows.flow_crypto.get_private_key",
            return_value=private_key,
        ), patch(
            "apps.whatsapp_flows.registration_service.send_mail",
            return_value=1,
        ) as mail_mock, patch(
            "apps.whatsapp_flows.registration_service.secrets.randbelow",
            return_value=123456,
        ):
            result = send_flow("INIT")
            self.assertEqual(result["screen"], "ACCOUNT_SETUP")
            print("PASS: Encrypted INIT")

            result = send_flow("data_exchange", {
                "step": "START_REGISTRATION",
                "full_name": "NexaMart Test Customer",
                "email": email,
                "city": "Sahiwal",
            })
            self.assertEqual(result["screen"], "EMAIL_OTP")
            mail_mock.assert_called_once()
            print("PASS: Encrypted registration and OTP request")

            result = send_flow("data_exchange", {
                "step": "VERIFY_EMAIL",
                "otp": "123456",
            })
            self.assertEqual(result["screen"], "PASSWORD_SETUP")
            print("PASS: Encrypted OTP verification")

            result = send_flow("data_exchange", {
                "step": "COMPLETE_REGISTRATION",
                "password": password,
                "confirm_password": password,
            })
            self.assertEqual(result["screen"], "ACCOUNT_SUCCESS")
            print("PASS: Encrypted final registration")

        User = get_user_model()
        customer = User.objects.get(email=email)

        profile = CustomerProfile.objects.get(user=customer)
        self.assertEqual(profile.city, "Sahiwal")
        print("PASS: Customer city persisted as Sahiwal")

        self.assertTrue(customer.check_password(password))
        self.assertTrue(
            WhatsAppCustomerLink.objects.filter(
                phone_number_id=phone_id,
                wa_id=wa_id,
                customer=customer,
            ).exists()
        )
        print("PASS: Customer account and WhatsApp link verified")
