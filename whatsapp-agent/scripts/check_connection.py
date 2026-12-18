from app.config import Config
from app.store import Store

def main():
    c=Config.load();c.validate(live=False);s=Store(c)
    try:
        print('NexaMart health:',s.call('health/',method='GET'))
        rows=s.products('JBL');print('Product search OK. Results:',len(rows))
        print('Identity endpoint reachable:',isinstance(s.call('whatsapp/identity/',{'phone_number_id':c.phone_id,'wa_id':'0000000000'}).get('linked'),bool))
        print('Live read-only check complete. Does not place orders.')
    finally:s.close()
if __name__=='__main__':main()
