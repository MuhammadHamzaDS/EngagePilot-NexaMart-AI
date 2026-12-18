# LOCAL developer test; sends no WhatsApp messages. Actions are REAL on the configured backend.
import re,uuid
from app.config import Config
from app.store import Store,StoreError
from app.engine import Engine

def main():
    c=Config.load();c.validate(live=False);s=Store(c);e=Engine(s,c);state={}
    print('LOCAL TEST ONLY: use a dedicated NexaMart test account and test database. Writes are REAL.')
    if input('Type TEST to continue: ')!='TEST':return
    sender=input('Test WhatsApp sender digits: ').strip()
    if not re.fullmatch(r'[0-9]{5,32}',sender):raise ValueError('Use digits including country code')
    try:
        while True:
            text=input('You: ')
            if text=='/exit':break
            try:print('Agent:',e.reply(sender,text,state))
            except StoreError as exc:print('Store error:',exc.status,'— check store before retrying.')
    finally:s.close()
if __name__=='__main__':main()
