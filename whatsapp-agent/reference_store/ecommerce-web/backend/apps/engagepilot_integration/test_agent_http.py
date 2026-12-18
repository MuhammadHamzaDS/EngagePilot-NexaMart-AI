"""Real Django HTTP + real test-database integration, optionally enabled by release gate.
No external Meta API, no production account, no production database.
"""
import os,sys,unittest
from decimal import Decimal
from pathlib import Path
from uuid import uuid4
from django.test import LiveServerTestCase, override_settings
from apps.accounts.models import User
from apps.products.models import Category,Product
from apps.orders.models import Order
from apps.carts.models import CartItem
from .models import WhatsAppCustomerLink
from .test_customer_actions import CustomerActionIntegrationTests

@unittest.skipUnless(os.environ.get('NEXAMART_AGENT_TEST_ROOT'),'Set NEXAMART_AGENT_TEST_ROOT with agent dependencies installed')
@override_settings(ENGAGEPILOT_API_TOKEN='real-http-test-secret',ENGAGEPILOT_WHATSAPP_NOTIFY_ENABLED=False,NEXAMART_WHATSAPP_LIFECYCLE_ENABLED=False)
class AgentRealHTTPTests(LiveServerTestCase):
    checkout_fixture=CustomerActionIntegrationTests.checkout_fixture
    def setUp(self):
        root=Path(os.environ['NEXAMART_AGENT_TEST_ROOT']).resolve();sys.path.insert(0,str(root));self.addCleanup(lambda:sys.path.remove(str(root)))
        self.connection=str(uuid4());ctx=override_settings(ENGAGEPILOT_CONNECTION_ID=self.connection);ctx.enable();self.addCleanup(ctx.disable)
        self.alice=User.objects.create_user(username='real-http-test',email='real-http@example.test',password='Test123456!')
        category=Category.objects.create(name='Real HTTP category')
        self.product=Product.objects.create(category=category,name='Integration Headphones',sku='REAL-HTTP-101',description='Test only',price=Decimal('99.00'),stock=6,is_active=True)
        self.address,self.cart,self.method,self.rate=self.checkout_fixture()
        self.sender='923000000001';self.phone='123456789012'
        self.link=WhatsAppCustomerLink.objects.create(customer=self.alice,phone_number_id=self.phone,wa_id=self.sender)
        from app.config import Config
        from app.store import Store
        from app.engine import Engine
        c=Config(self.live_server_url,'real-http-test-secret',self.connection,self.live_server_url+'/account','test-secret','test-verify','test-wa',self.phone,'v25.0')
        self.store=Store(c);self.addCleanup(self.store.close);self.engine=Engine(self.store,c);self.state={}
    def say(self,t):return self.engine.reply(self.sender,t,self.state)
    def test_agent_checkout_over_real_http(self):
        """Engine → HTTP sockets → DRF → test DB/migrations → persisted order."""
        self.assertIn('Integration Headphones',self.say('search Integration Headphones'))
        self.assertIn('198.00',self.say('show cart'))
        self.assertIn('Select saved address',self.say('checkout'))
        self.assertIn('Select delivery',self.say('1'))
        self.assertIn('Select payment',self.say('1'))
        summary=self.say('COD');self.assertIn('208.00',summary)
        self.assertEqual(Order.objects.filter(customer=self.alice).count(),0)
        confirmation='CONFIRM ORDER '+self.state['flow']['token']
        self.assertIn('Order not placed',self.say('yes'))
        reply=self.say(confirmation);order=Order.objects.get(customer=self.alice)
        self.assertIn(order.order_number,reply);self.assertEqual(order.total_amount,Decimal('208.00'))
        self.assertFalse(CartItem.objects.filter(cart=self.cart).exists())
        self.product.refresh_from_db();self.assertEqual(self.product.stock,4)
        self.say(confirmation);self.assertEqual(Order.objects.filter(customer=self.alice).count(),1)
        self.link.delete();self.assertIn('Connect WhatsApp',self.say('show cart'))
