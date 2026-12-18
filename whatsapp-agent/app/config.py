import os, re
from dataclasses import dataclass
from uuid import UUID
from urllib.parse import urlparse
from dotenv import load_dotenv

@dataclass(frozen=True)
class Config:
    store_url: str
    store_token: str
    connection: str
    account_url: str
    app_secret: str
    verify_token: str
    wa_token: str
    phone_id: str
    graph_version: str
    db: str = 'data/agent.sqlite3'
    groq_key: str = ''
    groq_model: str = ''
    lifecycle_template: str = ''
    lifecycle_language: str = 'en_US'
    monitor_token: str = ''

    @classmethod
    def load(cls):
        load_dotenv()
        g=lambda k,d='': os.getenv(k,d).strip()
        c=cls(g('NEXAMART_URL','http://127.0.0.1:8001').rstrip('/'),g('NEXAMART_TOKEN'),g('NEXAMART_CONNECTION_ID'),g('NEXAMART_ACCOUNT_URL','http://127.0.0.1:5173/account'),g('META_APP_SECRET'),g('WHATSAPP_VERIFY_TOKEN'),g('WHATSAPP_ACCESS_TOKEN'),g('WHATSAPP_PHONE_NUMBER_ID'),g('WHATSAPP_GRAPH_VERSION'),g('AGENT_DB','data/agent.sqlite3'),g('GROQ_API_KEY'),g('GROQ_MODEL'),g('WHATSAPP_LIFECYCLE_TEMPLATE'),g('WHATSAPP_TEMPLATE_LANGUAGE','en_US'),g('AGENT_MONITOR_TOKEN'))
        return c

    def validate(self, live=True):
        if not self.store_token: raise ValueError('NEXAMART_TOKEN missing')
        UUID(self.connection)
        for url in (self.store_url,self.account_url):
            p=urlparse(url)
            if not p.hostname or (p.scheme!='https' and not (p.scheme=='http' and p.hostname in ('127.0.0.1','localhost','::1'))): raise ValueError('Use HTTPS (HTTP only for local testing)')
        if not self.phone_id.isdecimal(): raise ValueError('WHATSAPP_PHONE_NUMBER_ID invalid')
        if live and (not all((self.app_secret,self.verify_token,self.wa_token)) or not re.fullmatch(r'v\d+\.\d+',self.graph_version)): raise ValueError('Complete Meta webhook configuration')
        if bool(self.groq_key)!=bool(self.groq_model): raise ValueError('Set both GROQ_API_KEY and GROQ_MODEL or neither')
