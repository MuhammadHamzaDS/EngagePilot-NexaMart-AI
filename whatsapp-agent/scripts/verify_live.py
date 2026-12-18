"""Live, read-only preflight. Never sends a WhatsApp message or places an order."""
import argparse,json,re,sys,httpx
from app.config import Config
from app.store import Store,StoreError

def verify(c,store_only=False,sender=None):
    checks={};c.validate(live=not store_only);s=Store(c)
    try:
        checks['django_connector_health']=s.call('health/',method='GET').get('status')=='ready'
        checks['catalog_api']=isinstance(s.products('headphones'),list)
        checks['identity_api']=isinstance(s.call('whatsapp/identity/',{'phone_number_id':c.phone_id,'wa_id':sender or '0000000000'}).get('linked'),bool)
        checks['public_store_settings']=isinstance(s.public_settings(),dict)
        if sender:
            cid=s.identity(sender);checks['test_customer_linked']=bool(cid)
            if cid:checks['test_customer_cart']=isinstance(s.cart(cid).get('lines'),list);checks['test_customer_orders']=isinstance(s.orders(cid),list)
        if c.lifecycle_template:checks['lifecycle_feed']=isinstance(s.lifecycle_pending(),list)
        if not store_only:
            with httpx.Client(timeout=15) as client:
                r=client.get(f'https://graph.facebook.com/{c.graph_version}/{c.phone_id}',params={'fields':'id,display_phone_number'},headers={'Authorization':'Bearer '+c.wa_token})
                checks['meta_sender_authorized']=r.is_success and str(r.json().get('id',''))==c.phone_id
                r=client.get('http://127.0.0.1:8002/health');checks['local_webhook']=r.is_success
                r=client.get('http://127.0.0.1:8002/webhook',params={'hub.mode':'subscribe','hub.verify_token':c.verify_token,'hub.challenge':'preflight-challenge'});checks['local_webhook_challenge']=r.is_success and r.text=='preflight-challenge'
    finally:s.close()
    return checks

def main():
    p=argparse.ArgumentParser();p.add_argument('--store-only',action='store_true');p.add_argument('--test-sender',help='Authorized, linked TEST customer number (digits only).');a=p.parse_args()
    if a.test_sender and not re.fullmatch(r'[0-9]{5,32}',a.test_sender):raise SystemExit('Invalid test sender')
    try:checks=verify(Config.load(),a.store_only,a.test_sender)
    except (StoreError,httpx.HTTPError,ValueError,KeyError,TypeError) as exc:
        print('FAIL: preflight could not complete:',type(exc).__name__,getattr(exc,'status',''));return 1
    print(json.dumps(checks,indent=2));print('Read-only checks only; do real test purchase and confirm delivery from a test phone.')
    return 0 if checks and all(checks.values()) else 1
if __name__=='__main__':sys.exit(main())
