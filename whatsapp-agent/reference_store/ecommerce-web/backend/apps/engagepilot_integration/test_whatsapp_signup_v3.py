"""Database-backed V3 tests. Run on an isolated PostgreSQL TEST DB with manage.py test."""
import re
from uuid import uuid4

from django.conf import settings
from django.core import mail
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from apps.accounts.models import User
from .models import WhatsAppCustomerLink, WhatsAppEmailChallenge


@override_settings(
    EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
    DEFAULT_FROM_EMAIL='NexaMart <tests@localhost>',
    NEXAMART_PUBLIC_PASSWORD_ORIGIN='https://example.test',
    ENGAGEPILOT_API_TOKEN='test_v3_service_token',
    ENGAGEPILOT_CONNECTION_ID='9b6e6cb3-f43c-4c38-8897-f0715c6e3143',
)
class WhatsAppSignupV3Tests(TestCase):
    def setUp(self):
        self.api = APIClient()
        self.api.credentials(HTTP_AUTHORIZATION='Bearer test_v3_service_token',
                             HTTP_X_ENGAGEPILOT_CONNECTION_ID='9b6e6cb3-f43c-4c38-8897-f0715c6e3143')
        self.base = '/api/integrations/engagepilot/whatsapp/'
        self.sender = {'phone_number_id':'100000000001','wa_id':'923001234567'}

    def otp(self):
        return re.search(r'\b\d{6}\b', mail.outbox[-1].body).group(0)

    def start(self, email='newcustomer@example.com', mode='REGISTER'):
        return self.api.post(self.base+'signup/start/', {**self.sender,'email':email,'full_name':'Ali Ahmed','mode':mode},format='json')

    def verify(self, code):
        return self.api.post(self.base+'signup/verify/', {**self.sender,'code':code},format='json')

    def test_signup_otp_password_same_django_user_and_replay(self):
        response=self.start()
        self.assertEqual(response.status_code,200,response.data)
        self.assertEqual(User.objects.filter(email='newcustomer@example.com').count(),0)
        self.assertEqual(len(mail.outbox),1)
        self.assertEqual(self.verify('111111').status_code,400)
        success=self.verify(self.otp())
        self.assertEqual(success.status_code,200,success.data)
        self.assertEqual(success.data['status'],'password_required')
        link=success.data['password_setup_url']
        token=link.split('#token=')[1]
        self.assertNotIn(token, link.split('#')[0])
        self.assertEqual(User.objects.filter(email='newcustomer@example.com').count(),0)
        # Public form takes a token, not a logged-in session.
        public=APIClient()
        complete=public.post(self.base+'signup/complete/',{'token':token,'password':'UniquePassword_2026_!T'},format='json',secure=True)
        self.assertEqual(complete.status_code,200,complete.data)
        user=User.objects.get(email='newcustomer@example.com')
        self.assertTrue(user.check_password('UniquePassword_2026_!T'))
        self.assertEqual(WhatsAppCustomerLink.objects.get(wa_id=self.sender['wa_id']).customer,user)
        replay=public.post(self.base+'signup/complete/',{'token':token,'password':'OtherPassword_2026_!T'},format='json',secure=True)
        self.assertEqual(replay.status_code,400)
        self.assertEqual(WhatsAppEmailChallenge.objects.count(),0)

    def test_existing_website_account_link_via_email_otp(self):
        user=User.objects.create_user(username='test_customer_v3',email='existingcustomer@example.com',password='StoredWebsitePassword_2026!',role=User.Role.CUSTOMER)
        self.assertEqual(self.start(email=user.email,mode='LINK').status_code,200)
        result=self.verify(self.otp())
        self.assertEqual(result.status_code,200,result.data)
        self.assertTrue(result.data['linked'])
        self.assertEqual(WhatsAppCustomerLink.objects.get(wa_id=self.sender['wa_id']).customer_id,user.pk)
        self.assertTrue(user.check_password('StoredWebsitePassword_2026!'))

    def test_no_duplicate_or_unverified_customer(self):
        User.objects.create_user(username='existing_test_v3',email='newcustomer@example.com',password='StoredWebsitePassword_2026!',role=User.Role.CUSTOMER)
        self.assertEqual(self.start().status_code,409)
        self.assertEqual(WhatsAppEmailChallenge.objects.count(),0)

    def test_otp_wrong_many_times_and_not_reusable(self):
        self.assertEqual(self.start().status_code,200)
        right=self.otp()
        wrong='000000' if right!='000000' else '111111'
        for _ in range(5):
            self.assertEqual(self.verify(wrong).status_code,400)
        self.assertEqual(self.verify(right).status_code,400)
        self.assertEqual(User.objects.count(),0)
