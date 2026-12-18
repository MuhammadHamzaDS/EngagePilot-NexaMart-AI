from uuid import uuid4
from django.test import override_settings
from django.urls import reverse
from rest_framework.test import APITestCase
from apps.accounts.models import User
from apps.orders.models import Order
from .models import WhatsAppCustomerLink, WhatsAppLifecycleEvent

@override_settings(NEXAMART_WHATSAPP_LIFECYCLE_ENABLED=True,NEXAMART_WHATSAPP_PHONE_ID='123',ENGAGEPILOT_API_TOKEN='test-token',ENGAGEPILOT_WHATSAPP_NOTIFY_ENABLED=False)
class LifecycleTests(APITestCase):
    def setUp(self):
        self.connection=str(uuid4());ctx=override_settings(ENGAGEPILOT_CONNECTION_ID=self.connection);ctx.enable();self.addCleanup(ctx.disable)
        self.buyer=User.objects.create_user(username='lifecycle-buyer',email='life@example.test',password='Example1234!')
        self.link=WhatsAppCustomerLink.objects.create(customer=self.buyer,phone_number_id='123',wa_id='923000000001',notifications_opt_in=True)
        self.order=Order.objects.create(customer=self.buyer,subtotal=100,total_amount=100,recipient_name="Test",recipient_phone="03000000000",address_line_1="Test Street",city="Test City",province="Punjab")
    def call(self,name,**data):
        return self.client.post(reverse('engagepilot_integration:lifecycle-'+name),{'phone_number_id':'123',**data},format='json',HTTP_AUTHORIZATION='Bearer test-token',HTTP_X_ENGAGEPILOT_CONNECTION_ID=self.connection)
    def test_created_ack_and_status(self):
        events=self.call('pending').data['events'];self.assertEqual(len(events),1)
        i=events[0];self.assertEqual(self.call('event',event_id=i).data['order_number'],self.order.order_number)
        self.assertTrue(self.call('ack',event_id=i).data['accepted']);self.assertEqual(self.call('pending').data['events'],[])
        self.order.status=Order.Status.SHIPPED;self.order.save(update_fields=['status'])
        ids=self.call('pending').data['events'];self.assertEqual(len(ids),1)
        self.assertEqual(self.call('event',event_id=ids[0]).data['update'],'Order status: Shipped')
        self.link.notifications_opt_in=False;self.link.save(update_fields=['notifications_opt_in'])
        self.assertEqual(self.call('event',event_id=ids[0]).status_code,404)
    def test_disabled_and_wrong_phone(self):
        self.assertEqual(self.call('pending',phone_number_id='999').status_code,403)
        with override_settings(NEXAMART_WHATSAPP_LIFECYCLE_ENABLED=False):self.assertEqual(self.call('pending').status_code,403)
    def test_duplicate_status_is_not_queued(self):
        self.order.status=Order.Status.CONFIRMED;self.order.save(update_fields=['status']);self.order.save(update_fields=['status'])
        self.assertEqual(WhatsAppLifecycleEvent.objects.count(),2)
