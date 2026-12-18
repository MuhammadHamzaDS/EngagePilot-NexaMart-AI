"""V3 agent-to-Django HTTP contract tests (no credentials or network required)."""
import httpx
import pytest
from app.engine import Engine
from app.store import Store
from app.router import route
from app.language import normalize
from test_agent import Backend, config, SENDER, CID, ADDRESS, ORDER


class V3Backend(Backend):
    def __init__(self):
        super().__init__()
        self.linked.pop(SENDER)
        self.otp='123456'
        self.auth_mode=None

    def handle(self,req):
        p=req.url.path.removeprefix('/api/integrations/engagepilot/')
        d=__import__('json').loads(req.content) if req.content else {}
        if p=='whatsapp/signup/start/':
            self.requests.append((p,d))
            self.auth_mode=d['mode']
            if d['email'].endswith('@invalid.test'):
                return httpx.Response(400,json={'detail':'Invalid email'})
            return httpx.Response(200,json={'status':'otp_sent'})
        if p=='whatsapp/signup/verify/':
            self.requests.append((p,d))
            if d['code']!=self.otp:
                return httpx.Response(400,json={'detail':'Wrong code'})
            if self.auth_mode=='LINK':
                self.linked[SENDER]=CID
                return httpx.Response(200,json={'status':'linked','linked':True})
            return httpx.Response(200,json={'status':'password_required','password_setup_url':'http://127.0.0.1:8001/api/integrations/engagepilot/whatsapp/password-setup/#token=dummy','expires_in_seconds':900})
        if p=='capabilities/customer/action/' and d['action']=='tickets.get':
            return httpx.Response(200,json={'ticket':{'ticket_number':'TKT-TEST','status':'OPEN','subject':'Damaged headphones','order_number':'ORD-TEST55'}})
        return super().handle(req)


@pytest.fixture
def system(tmp_path):
    c=config(tmp_path)
    backend=V3Backend()
    store=Store(c,httpx.MockTransport(backend.handle))
    engine=Engine(store,c)
    yield backend,engine,{}
    store.close()


def test_signup_email_otp_and_password_link_without_chat_password(system):
    backend,engine,state=system
    assert 'naam' in engine.reply(SENDER,'account bana do',state)
    assert 'email' in engine.reply(SENDER,'Ali Ahmed',state)
    assert 'OTP' in engine.reply(SENDER,'new@example.com',state)
    assert backend.requests[-1][1]['mode']=='REGISTER'
    assert 'ghalat' in engine.reply(SENDER,'000000',state)
    msg=engine.reply(SENDER,'123456',state)
    assert '#token=dummy' in msg
    assert 'Password WhatsApp chat mein MAT' in msg
    assert 'password' in engine.reply(SENDER,'MySecretPassword_123!',state).lower()
    backend.linked[SENDER]=CID  # Backend created the real account via separate password form.
    assert 'account ready' in engine.reply(SENDER,'DONE',state)
    assert state.get('cid')==CID


def test_existing_website_customer_links_with_email_otp(system):
    backend,engine,state=system
    assert 'registered email' in engine.reply(SENDER,'login',state)
    assert 'OTP' in engine.reply(SENDER,'existing@example.com',state)
    assert backend.requests[-1][1]['mode']=='LINK'
    assert 'linked' in engine.reply(SENDER,'123456',state)
    assert backend.linked[SENDER]==CID
    assert state.get('flow') is None


def test_complaint_is_order_scoped_and_requires_confirmation(system):
    backend,engine,state=system
    backend.linked[SENDER]=CID
    backend.orders=[ORDER]
    assert 'order' in engine.reply(SENDER,'My headphones are damaged',state).lower()
    assert 'ORD-TEST55' in engine.reply(SENDER,'1',state) or state['flow']['order_name']=='ORD-TEST55'
    summary=engine.reply(SENDER,'Left side speaker is not working',state)
    assert 'COMPLAINT SUMMARY' in summary and 'DAMAGED_PRODUCT' in summary
    assert not any(p=='capabilities/customer/action/' and d.get('action')=='tickets.create' for p,d in backend.requests)
    assert 'TKT-TEST' in engine.reply(SENDER,'CONFIRM TICKET',state)
    calls=[d for p,d in backend.requests if p=='capabilities/customer/action/' and d.get('action')=='tickets.create']
    assert len(calls)==1
    assert calls[0]['arguments']['order_id']==55
    assert calls[0]['arguments']['category']=='DAMAGED_PRODUCT'
    assert 'TKT-TEST' in engine.reply(SENDER,'ticket status TKT-TEST',state)


def test_complaint_cannot_bind_other_order_or_auto_create(system):
    backend,engine,state=system
    backend.linked[SENDER]=CID
    backend.orders=[ORDER]
    engine.reply(SENDER,'complaint',state)
    assert 'Valid order' in engine.reply(SENDER,'ORD-SOMEONE-ELSE',state)
    assert not any(p=='capabilities/customer/action/' and d.get('action')=='tickets.create' for p,d in backend.requests)
    engine.reply(SENDER,'STOP',state)


@pytest.mark.parametrize('phrase,intent',[
    ('signup','signup'),('Account bana do','signup'),('create my account','signup'),
    ('login','login'),('mera account pehle se hai','login'),
    ('bank transfer karna hai','cod_only'),('Raast payment','cod_only'),
    ('my headphones are damaged','support'),('meri complaint register karo','support'),
    ('ticket status TKT-2026','ticket_status'),('reply ticket TKT-2026','ticket_reply'),
    ('mujhe headphones dikhao','search'),('show products','catalog'),
])
def test_new_intents(phrase,intent):
    assert route(phrase)[0]==intent


@pytest.mark.parametrize('phrase,intent',[
    ('مجھے ہیڈفون دکھاؤ','search'),
    ('مجھے اکاؤنٹ بناؤ','signup'),
    ('میری شکایت درج کرو','support'),
])
def test_urdu_script(phrase,intent):
    assert route(normalize(phrase))[0]==intent


def test_cod_only_no_bank_method_even_if_store_offers_it(system):
    backend,engine,state=system
    backend.linked[SENDER]=CID
    backend.qty=1
    backend.addresses=[ADDRESS]
    assert 'Select saved address' in engine.reply(SENDER,'checkout',state)
    assert 'Select delivery method' in engine.reply(SENDER,'1',state)
    result=engine.reply(SENDER,'1',state)
    assert 'Payment: CASH_ON_DELIVERY' in result
    assert 'Bank Transfer' not in result
    confirm='CONFIRM ORDER '+state['flow']['token']
    assert 'Order ID' in engine.reply(SENDER,confirm,state)
    calls=[d for p,d in backend.requests if p=='capabilities/customer/action/' and d.get('action')=='checkout.place']
    assert len(calls)==1 and calls[0]['arguments']['payment_method']=='CASH_ON_DELIVERY'
