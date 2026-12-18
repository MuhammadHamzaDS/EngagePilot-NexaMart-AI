import json, hmac, hashlib, copy
from pathlib import Path
import httpx, pytest
from fastapi.testclient import TestClient
from app.config import Config
from app.store import Store,StoreError
from app.engine import Engine
from app.main import create_app
from app.inbox import Inbox
from app.worker import tick
from app.whatsapp import WhatsApp,events,signed
from app.router import route
from app.policy import retrieve

SENDER='923001234567'; OTHER='923001234568'; PHONE='100000000001'
CID='customer:1'; PRODUCT={'id':'product:101','title':'JBL Headphones','description':'Wireless headphones','available':True,'price':{'minimum':'5900.00','maximum':'5900.00'},'image':{'url':'/media/jbl.jpg'},'variants':[]}
ADDRESS={'id':12,'recipient_name':'Test Buyer','phone_number':'+923001234567','address_line_1':'Test Street 1','address_line_2':'','city':'Sahiwal','province':'Punjab','postal_code':'','country':'Pakistan'}
ORDER={'order_id':'order:55','order_name':'ORD-TEST55','fulfillment_status':'PENDING','financial_status':'PENDING','total_amount':'6050.00','potentially_cancellable':True,'items':[{'line_item_id':'order-item:1','product_title':'JBL Headphones','quantity':1}]}

def config(tmp):return Config('http://127.0.0.1:8001','test-token','9b6e6cb3-f43c-4c38-8897-f0715c6e3143','http://127.0.0.1:5173/account','app-secret','verify-token','test-wa-token',PHONE,'v25.0',str(tmp/'test.sqlite3'))

class Backend:
    """HTTP contract double based on recovered Django URLconf/serializers, not a real Django DB."""
    def __init__(self):
        self.linked={SENDER:CID,OTHER:'customer:2'};self.qty=0;self.addresses=[];self.orders=[];self.requests=[];self.receipts={};self.place_count=0;self.changed=False;self.timeout_after_place=False;self.cod=True;self.order_status='PENDING'
    def cart(self):
        line={'line_id':'cart-item:1','product_title':'JBL Headphones','variant_title':None,'quantity':self.qty,'line_total':f'{5900*self.qty:.2f}','unit_price':'5900.00','product_id':'product:101'}
        return {'cart_id':'cart:1','lines':[line] if self.qty else [],'subtotal_amount':f'{5900*self.qty:.2f}','total_amount':f'{5900*self.qty:.2f}','currency':'PKR'}
    def handle(self,req):
        assert req.headers['authorization']=='Bearer test-token'
        assert req.headers['x-engagepilot-connection-id']=='9b6e6cb3-f43c-4c38-8897-f0715c6e3143'
        p=req.url.path.removeprefix('/api/integrations/engagepilot/');d=json.loads(req.content) if req.content else {};self.requests.append((p,copy.deepcopy(d)))
        R=lambda data,status=200:httpx.Response(status,json=data)
        if p=='whatsapp/identity/':return R({'linked':d['wa_id'] in self.linked,'verified_customer_id':self.linked.get(d['wa_id'])})
        if p=='whatsapp/bind/':
            if d['code']!='ABC-TEST':return R({},400)
            self.linked[d['wa_id']]=CID;return R({'linked':True})
        if p=='health/':return R({'status':'ready'})
        if p=='capabilities/products/search/':return R({'products':[PRODUCT] if 'jbl' in d['query'].lower() or 'headphone' in d['query'].lower() else []})
        if p=='capabilities/inventory/check/':return R({'available_for_sale':True,'quantity_available':8})
        if p.startswith('capabilities/'):
            assert d['verified_customer_id'] in (CID,'customer:2')
            if d['verified_customer_id']!=CID:return R({'cart':{'cart_id':'cart:2','lines':[],'subtotal_amount':'0'}}) if p=='capabilities/cart/get/' else R({},404)
        if p=='capabilities/cart/get/':return R({'cart':self.cart()})
        if p=='capabilities/cart/add-item/':
            assert d['product_id']=='product:101';self.qty+=d['quantity'];return R({'cart':self.cart()})
        if p=='capabilities/cart/remove-item/':self.qty=0;return R({'cart':self.cart()})
        if p=='capabilities/cart/update-quantity/':self.qty=d['quantity'];return R({'cart':self.cart()})
        if p=='capabilities/cart/clear/':
            assert d['expected_line_ids']==['cart-item:1'];self.qty=0;return R({'message':'Cart emptied'})
        if p=='capabilities/orders/list/':return R({'orders':self.orders})
        if p=='capabilities/orders/resolve/':
            if d['order_reference']!=ORDER['order_name']:return R({},400)
            return R({**ORDER,'fulfillment_status':self.order_status})
        if p=='capabilities/orders/cancel/':self.order_status='CANCELLED';return R({**ORDER,'fulfillment_status':'CANCELLED'})
        if p=='capabilities/customer/action/':
            a=d['action'];v=d['arguments'];assert 'verified_customer_id' not in v
            if a=='addresses.list':return R({'addresses':self.addresses})
            if a=='addresses.add':self.addresses.append({'id':12,**v});return R({'address':self.addresses[-1]})
            if a=='shipping.methods':return R({'methods':[{'code':'STANDARD','name':'Standard','shipping_fee':'150.00','cod_available':self.cod}],'payment_methods':[{'value':'CASH_ON_DELIVERY','label':'Cash on Delivery'},{'value':'BANK_TRANSFER','label':'Bank Transfer'}]})
            if a=='checkout.quote':
                address=next(x for x in self.addresses if x['id']==v['address_id']);return R({'address_id':12,'address_snapshot':{k:address[k] for k in ADDRESS if k!='id'},'shipping_method_code':v['shipping_method_code'],'payment_method':v['payment_method'],'shipping_fee':'150.00','subtotal':f'{5900*self.qty:.2f}','total_amount':f'{5900*self.qty+150:.2f}','items':[{'product_title':'JBL Headphones','quantity':self.qty}]})
            if a=='checkout.place':
                key=v['idempotency_key']
                if key in self.receipts:return R(self.receipts[key])
                if self.changed or not self.qty:return R({},400)
                assert v['expected_lines']==[{'line_id':'cart-item:1','quantity':self.qty}];assert v['expected_total_amount']==f'{5900*self.qty+150:.2f}';assert v['expected_address']['city']=='Sahiwal'
                self.place_count+=1;self.qty=0;self.orders.append(ORDER)
                r={'order_number':'ORD-TEST55','order':{'status':'PENDING','payment_status':'PENDING','total_amount':v['expected_total_amount']}};self.receipts[key]=r
                if self.timeout_after_place:raise httpx.ReadTimeout('simulated dropped response',request=req)
                return R(r)
            if a.startswith('wishlist.'):
                if a!='wishlist.list':assert v['product_reference']=='product:101'
                return R({'message':'Wishlist changed','items':[{'product':{'name':'JBL Headphones'}}]})
            if a=='shipments.track':return R({'shipment':{'shipment_number':'SHIP1','status':'SHIPPED','tracking_number':'TRACK1'}})
            if a=='tickets.create':return R({'ticket':{'ticket_number':'TKT-TEST'}})
            if a=='tickets.list':return R({'tickets':[]})
            if a=='returns.list':return R({'returns':[]})
            if a=='returns.create':
                assert v['items']==[{'order_item_id':'order-item:1','quantity':1}];return R({'return_request':{'return_number':'RET-TEST'}})
        raise AssertionError((p,d))

@pytest.fixture
def fixture(tmp_path):
    c=config(tmp_path);b=Backend();s=Store(c,httpx.MockTransport(b.handle));e=Engine(s,c);state={}
    yield c,b,e,state
    s.close()

def say(e,state,t,sender=SENDER):return e.reply(sender,t,state)

def quote(b,e,s):
    b.qty=1;b.addresses=[ADDRESS.copy()]
    assert 'Select saved address' in say(e,s,'checkout')
    assert 'Select delivery' in say(e,s,'1')
    assert 'PKR 6050.00' in say(e,s,'1')
    return 'CONFIRM ORDER '+s['flow']['token']

def test_full_checkout_new_address(fixture):
    c,b,e,s=fixture
    assert 'JBL' in say(e,s,'search headphones')
    assert 'Wireless' in say(e,s,'details 1')
    assert 'Added' in say(e,s,'add JBL headphone')
    assert '5900.00' in say(e,s,'show cart')
    assert 'full name' in say(e,s,'checkout')
    for v in ['Test Buyer','Sahiwal','Test Street 1','skip','Punjab','skip','Pakistan','same']:
        result=say(e,s,v)
    assert 'SAVE ADDRESS' in result and b.addresses==[]
    assert 'Select delivery' in say(e,s,'SAVE ADDRESS')
    assert '6050.00' in say(e,s,'1')
    token=s['flow']['token'];assert b.place_count==0
    assert 'Order not placed' in say(e,s,'yes');assert b.place_count==0
    assert 'Order ID: ORD-TEST55' in say(e,s,'CONFIRM ORDER '+token)
    assert b.place_count==1 and b.qty==0
    say(e,s,'CONFIRM ORDER '+token);assert b.place_count==1
    assert 'ORD-TEST55' in say(e,s,'my orders')

def test_cart_changed_rejected(fixture):
    c,b,e,s=fixture;confirm=quote(b,e,s);b.changed=True
    assert 'Store rejected' in say(e,s,confirm);assert b.place_count==0 and 'flow' not in s

def test_timeout_retry_same_idempotency(fixture):
    c,b,e,s=fixture;confirm=quote(b,e,s);b.timeout_after_place=True
    assert 'SAME confirmation' in say(e,s,confirm);assert b.place_count==1
    assert 'ORD-TEST55' in say(e,s,confirm);assert b.place_count==1

def test_unlinked_and_revoked_identity(fixture):
    c,b,e,s=fixture;b.linked.pop(SENDER)
    assert 'SIGNUP' in say(e,s,'show cart');assert not any('/cart/' in p for p,d in b.requests)
    assert 'linked successfully' in say(e,s,'LINK ABC-TEST')
    confirm=quote(b,e,s);b.linked.pop(SENDER)
    say(e,s,confirm);assert b.place_count==0 and 'flow' not in s

def test_sender_isolation(fixture):
    c,b,e,s=fixture;confirm=quote(b,e,s);other={}
    assert 'empty' in say(e,other,'show cart',OTHER)
    say(e,other,confirm,OTHER);assert b.place_count==0
    assert 'ORD-TEST55' in say(e,s,confirm)

def test_cart_mutations_and_clear(fixture):
    c,b,e,s=fixture
    assert 'Added' in say(e,s,'add 2 JBL headphones');assert b.qty==2
    assert '17700' in say(e,s,'quantity 1 3');assert b.qty==3
    assert 'CONFIRM CLEAR' in say(e,s,'clear cart');assert b.qty==3
    say(e,s,'stop');assert b.qty==3
    say(e,s,'remove 1');assert b.qty==0
    say(e,s,'add JBL headphones');say(e,s,'clear cart');say(e,s,'confirm clear');assert b.qty==0

def test_wishlist_stock_tracking_and_cancellation(fixture):
    c,b,e,s=fixture
    assert 'Stock quantity: 8' in say(e,s,'stock JBL headphones')
    assert 'Wishlist changed' in say(e,s,'wishlist add JBL headphones')
    assert 'JBL' in say(e,s,'wishlist')
    assert 'Wishlist changed' in say(e,s,'wishlist remove JBL headphones')
    assert 'TRACK1' in say(e,s,'track ORD-TEST55')
    assert 'CONFIRM CANCEL' in say(e,s,'cancel order ORD-TEST55')
    assert b.order_status=='PENDING';assert 'CANCELLED' in say(e,s,'CONFIRM CANCEL')

def test_ticket_and_return(fixture):
    c,b,e,s=fixture
    say(e,s,'support');say(e,s,'GENERAL');say(e,s,'Please check my order')
    assert 'TKT-TEST' in say(e,s,'CONFIRM TICKET')
    b.orders=[{**ORDER,'fulfillment_status':'DELIVERED'}]
    say(e,s,'return');say(e,s,'1');say(e,s,'1');say(e,s,'1');say(e,s,'1');say(e,s,'skip')
    assert 'RET-TEST' in say(e,s,'CONFIRM RETURN')

def test_cod_unavailable(fixture):
    c,b,e,s=fixture;b.qty=1;b.addresses=[ADDRESS];b.cod=False
    say(e,s,'checkout');say(e,s,'1');r=say(e,s,'1')
    assert 'COD available nahi' in r
    assert 'COD available nahi' in say(e,s,'1')

def test_retrieval_requires_approved_policy(tmp_path):
    assert 'No approved' in retrieve('return policy',tmp_path)
    (tmp_path/'return.txt').write_text('Return requests are reviewed by store staff.',encoding='utf-8')
    assert 'reviewed by store staff' in retrieve('return policy',tmp_path)

@pytest.mark.parametrize('text,intent',[('show cart','cart'),('Add JBL headphones to cart','add'),('mujhe headphones chahiye','search'),('return policy','policy'),('order status ORD-TEST','status'),('order karo','checkout'),('remove 1','remove')])
def test_routing(text,intent):assert route(text)[0]==intent

def event_payload(mid='wamid.test',sender=SENDER,body='show cart',phone=PHONE):
    return {'object':'whatsapp_business_account','entry':[{'changes':[{'field':'messages','value':{'metadata':{'phone_number_id':phone},'messages':[{'id':mid,'from':sender,'type':'text','text':{'body':body}}]}}]}]}

def send_webhook(client,c,payload,good=True):
    raw=json.dumps(payload).encode();sig='sha256='+hmac.new(c.app_secret.encode(),raw,hashlib.sha256).hexdigest() if good else 'sha256=bad'
    return client.post('/webhook',content=raw,headers={'X-Hub-Signature-256':sig,'Content-Type':'application/json'})

def test_webhook_and_worker_duplicate(fixture):
    c,b,e,s=fixture;b.qty=1;sent=[]
    wa=WhatsApp(c,httpx.MockTransport(lambda req:(sent.append(json.loads(req.content)),httpx.Response(200,json={'messages':[{'id':'out-1'}]}))[1]))
    with TestClient(create_app(c)) as client:
        assert client.get('/webhook',params={'hub.mode':'subscribe','hub.verify_token':'verify-token','hub.challenge':'123'}).text=='123'
        assert client.get('/webhook',params={'hub.mode':'subscribe','hub.verify_token':'wrong','hub.challenge':'123'}).status_code==403
        assert send_webhook(client,c,event_payload(),False).status_code==403
        assert send_webhook(client,c,event_payload(phone='wrong')).status_code==200
        assert send_webhook(client,c,event_payload()).status_code==200
        assert send_webhook(client,c,event_payload()).status_code==200
        i=Inbox(c.db);assert i.counts()=={'pending':1}
        assert tick(i,e,wa);assert tick(i,e,wa);assert not tick(i,e,wa)
        assert i.counts()=={'sent':1};assert len(sent)==1;assert sent[0]['to']==SENDER;assert '5900' in sent[0]['text']['body']
    wa.close()

def test_persisted_checkout_and_duplicate_confirmation(fixture):
    c,b,e,s=fixture;b.qty=1;b.addresses=[ADDRESS]
    class LocalWA:
        def send(self,*args):pass
    wa=LocalWA();i=Inbox(c.db)
    for n,t in enumerate(['checkout','1','1','1']):
        i.put([(str(n),SENDER,t)]);assert tick(i,e,wa);assert tick(i,e,wa)
    # New Inbox/Engine after simulated process restart still remembers confirmation.
    i=Inbox(c.db);token=i.state(SENDER)['flow']['token'];confirm='CONFIRM ORDER '+token
    i.put([('5',SENDER,confirm),('5',SENDER,confirm)]);assert tick(i,e,wa);assert tick(i,e,wa);assert not tick(i,e,wa)
    assert b.place_count==1
    i.put([('6',SENDER,confirm)]);tick(i,e,wa);tick(i,e,wa);assert b.place_count==1

def test_inbox_does_not_replay_uncertain_write(tmp_path):
    i=Inbox(str(tmp_path/'x.db'));i.put([('mid',SENDER,'add JBL')]);assert i.claim()['id']=='mid'
    assert Inbox(str(tmp_path/'x.db')).claim() is None
    assert i.counts()=={'processing':1}

def test_outgoing_failure_does_not_duplicate(fixture):
    c,b,e,s=fixture;i=Inbox(c.db);i.put([('1',SENDER,'my orders')]);class_wa=type('WA',(),{'send':lambda *a: (_ for _ in ()).throw(RuntimeError('disconnect'))})
    tick(i,e,class_wa());tick(i,e,class_wa());assert i.counts()=={'delivery_uncertain':1};assert not tick(i,e,class_wa())

def test_live_policy_fallback(fixture,monkeypatch,tmp_path):
    c,b,e,s=fixture;monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(e.store,'public_settings',lambda:{'return_window_days':7,'allow_cash_on_delivery':True,'allow_bank_transfer':False})
    assert '7 days' in say(e,s,'return policy')
    assert 'Cash on Delivery' in say(e,s,'payment methods')
    assert 'Bank Transfer' not in say(e,s,'payment methods')

def test_public_settings_no_private_auth(tmp_path):
    c=config(tmp_path)
    def check(req):
        assert req.url.path=='/api/store-settings/' and 'authorization' not in req.headers
        return httpx.Response(200,json={'return_window_days':7})
    s=Store(c,httpx.MockTransport(check));assert s.public_settings()['return_window_days']==7;s.close()
