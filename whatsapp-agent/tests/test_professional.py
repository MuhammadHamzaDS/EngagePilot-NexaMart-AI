import dataclasses,json,time
import httpx,pytest
from fastapi.testclient import TestClient
from app.inbox import Inbox
from app.engine import Engine
from app.whatsapp import WhatsApp,receipts
from app.main import create_app
from app.lifecycle import poll,deliver
from app.worker import tick
from app.store import StoreError
from test_agent import config,fixture,say,quote,SENDER,PHONE,event_payload,send_webhook

class Notices:
    def __init__(self):self.acked=set();self.eligible=True;self.fail_ack=False
    def lifecycle_pending(self):return [101] if 101 not in self.acked else []
    def lifecycle_ack(self,i):
        if self.fail_ack:raise StoreError(503)
        self.acked.add(int(i))
    def lifecycle_event(self,i):return {'eligible':self.eligible,'to':SENDER,'order_number':'ORD-TEST','update':'Order status: Shipped'}

class NoticeWA:
    def __init__(self):self.sent=[]
    def send_template(self,*args):self.sent.append(args);return 'wamid.notice'

def test_lifecycle_ack_after_durable_enqueue(tmp_path):
    c=dataclasses.replace(config(tmp_path),lifecycle_template='order_update');i=Inbox(c.db);s=Notices();w=NoticeWA();s.fail_ack=True
    with pytest.raises(StoreError):poll(i,s)
    assert i.metrics()['notifications']=={'ready':1}
    s.fail_ack=False;poll(i,s);poll(i,s)
    assert i.metrics()['notifications']=={'ready':1}
    assert deliver(i,s,w,c);assert not deliver(i,s,w,c);assert len(w.sent)==1
    assert i.metrics()['notifications']=={'sent':1}
    assert w.sent[0][-2:]==('ORD-TEST','Order status: Shipped')

def test_optout_suppresses_queued_notice(tmp_path):
    c=config(tmp_path);i=Inbox(c.db);s=Notices();w=NoticeWA();poll(i,s);s.eligible=False
    assert deliver(i,s,w,c);assert not w.sent;assert i.metrics()['notifications']=={'suppressed':1}

def test_duplicate_notice_after_crash_not_replayed(tmp_path):
    c=config(tmp_path);i=Inbox(c.db);s=Notices();poll(i,s);i.claim_notice();i.recover()
    assert i.metrics()['notifications']=={'delivery_uncertain':1};assert not deliver(i,s,NoticeWA(),c)

def test_checkout_recovery_after_actual_commit_simulated(fixture):
    c,b,e,state=fixture;confirm=quote(b,e,state);i=Inbox(c.db)
    with i.db() as db:db.execute('INSERT INTO sessions VALUES (?,?)',(SENDER,json.dumps(state)))
    i.put([('confirm',SENDER,confirm)]);event=i.claim()
    # Backend committed but process died before storing reply.
    assert 'Order ID' in say(e,state,confirm);assert b.place_count==1
    i.recover();wa=type('WA',(),{'send':lambda *a:'wamid.recovered'})()
    assert tick(i,e,wa);assert tick(i,e,wa);assert b.place_count==1
    assert i.counts()=={'sent':1}

def test_non_idempotent_write_not_replayed_after_crash(fixture):
    c,b,e,s=fixture;i=Inbox(c.db);i.put([('add',SENDER,'add JBL headphone')]);i.claim()
    i.recover();assert i.counts()=={'ready':1};assert b.qty==0
    assert 'interrupted' in i.outgoing()['reply']

def test_explicit_429_retries_then_succeeds(fixture):
    c,b,e,s=fixture;i=Inbox(c.db);i.put([('a',SENDER,'show cart')]);calls=[]
    def handler(req):
        calls.append(req);return httpx.Response(429 if len(calls)==1 else 200,json={'messages':[{'id':'wamid.ok'}]})
    w=WhatsApp(c,httpx.MockTransport(handler));tick(i,e,w);tick(i,e,w)
    assert i.counts()=={'ready':1};assert not tick(i,e,w)
    with i.db() as db:db.execute('UPDATE inbox SET due=0')
    assert tick(i,e,w);assert i.counts()=={'sent':1};assert len(calls)==2;w.close()

def test_metrics_auth_and_delivery_receipt_ordering(tmp_path):
    c=dataclasses.replace(config(tmp_path),monitor_token='test-monitor');i=Inbox(c.db);i.heartbeat()
    payload={'object':'whatsapp_business_account','entry':[{'changes':[{'field':'messages','value':{'metadata':{'phone_number_id':PHONE},'statuses':[{'id':'wamid.foo','status':'read'},{'id':'wamid.foo','status':'sent'}]}}]}]}
    with TestClient(create_app(c)) as client:
        assert client.get('/internal/metrics').status_code==403
        assert send_webhook(client,c,payload).status_code==200
        m=client.get('/internal/metrics',headers={'Authorization':'Bearer test-monitor'}).json()
        assert m['delivery_receipts']=={'read':1} and m['worker_age_seconds']<10
        payload['entry'][0]['changes'][0]['value']['metadata']['phone_number_id']='wrong'
        assert receipts(payload,PHONE)==[]

def test_whatsapp_confirm_button_contract(tmp_path):
    c=config(tmp_path);sent=[]
    w=WhatsApp(c,httpx.MockTransport(lambda req:(sent.append(json.loads(req.content)),httpx.Response(200,json={'messages':[{'id':'wamid.ok'}]}))[1]))
    w.send(SENDER,'FINAL ORDER SUMMARY\nPKR 6050.00\nType CONFIRM ORDER A1B2C3D4 to place this exact order, or EDIT ADDRESS / STOP.')
    buttons=sent[0]['interactive']['action']['buttons'];assert buttons[0]['reply']['id']=='CONFIRM ORDER A1B2C3D4'
    assert len(buttons)==3;w.close()

def test_template_contract(tmp_path):
    c=config(tmp_path);sent=[]
    w=WhatsApp(c,httpx.MockTransport(lambda req:(sent.append(json.loads(req.content)),httpx.Response(200,json={'messages':[{'id':'wamid.ok'}]}))[1]))
    w.send_template(SENDER,'order_update','en_US','ORD-TEST','Order status: Shipped')
    assert sent[0]['type']=='template';assert sent[0]['template']['components'][0]['parameters'][1]['text']=='Order status: Shipped';w.close()

def test_retention_scrubs_abandoned_address(tmp_path):
    i=Inbox(config(tmp_path).db);i.put([('a',SENDER,'private address')]);i.claim();i.finish({'id':'a','sender':SENDER},{'secret':'private'},'private reply');i.outgoing();i.send_result('a',True)
    with i.db() as db:db.execute('UPDATE inbox SET received=?',(time.time()-40*86400,))
    i.purge();assert i.state(SENDER)=={};i.put([('a',SENDER,'duplicate')]);assert i.counts()=={'sent':1}

def test_cod_only_even_when_bank_transfer_is_available_in_store(fixture):
    c,b,e,s=fixture;b.qty=1;b.addresses=[__import__('test_agent').ADDRESS]
    say(e,s,'checkout');say(e,s,'1')
    r=say(e,s,'1')
    assert 'Payment: CASH_ON_DELIVERY' in r
    assert s['flow']['args']['payment_method']=='CASH_ON_DELIVERY'
    assert 'Cash on Delivery' in say(e,s,'Bank transfer karna hai')
    assert b.place_count==0

def test_private_reply_suppressed_after_unlink(fixture):
    c,b,e,s=fixture;i=Inbox(c.db);i.put([('a',SENDER,'show cart')]);tick(i,e,None)
    b.linked.pop(SENDER)
    w=type('WA',(),{'send':lambda *args:pytest.fail('Old customer reply must not be sent')})()
    tick(i,e,w);assert i.counts()=={'suppressed':1}
