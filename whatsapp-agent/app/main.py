from contextlib import asynccontextmanager
import json,hmac
from fastapi import FastAPI,Request,HTTPException
from fastapi.responses import PlainTextResponse
from .config import Config
from .inbox import Inbox
from .whatsapp import signed,events,receipts

def create_app(config=None):
    c=config or Config.load()
    @asynccontextmanager
    async def lifespan(app):
        c.validate();app.state.inbox=Inbox(c.db);yield
    app=FastAPI(title='NexaMart WhatsApp Agent',lifespan=lifespan,docs_url=None,redoc_url=None,openapi_url=None)
    @app.get('/health')
    def health():return {'status':'ok','service':'NexaMart WhatsApp Agent'}
    @app.get('/internal/metrics')
    def metrics(request:Request):
        if not c.monitor_token or not hmac.compare_digest(request.headers.get('Authorization',''),'Bearer '+c.monitor_token):raise HTTPException(403,'Forbidden')
        return app.state.inbox.metrics()
    @app.get('/webhook')
    def verify(request:Request):
        q=request.query_params
        if q.get('hub.mode')=='subscribe' and c.verify_token and hmac.compare_digest(q.get('hub.verify_token',''),c.verify_token) and q.get('hub.challenge'):
            return PlainTextResponse(q['hub.challenge'])
        raise HTTPException(403,'Invalid verification')
    @app.post('/webhook')
    async def inbound(request:Request):
        raw=bytearray()
        async for chunk in request.stream():
            raw.extend(chunk)
            if len(raw)>1024*1024:raise HTTPException(413,'Payload too large')
        if not signed(bytes(raw),request.headers.get('X-Hub-Signature-256'),c.app_secret):raise HTTPException(403,'Invalid signature')
        try:
            payload=json.loads(raw);batch=events(payload,c.phone_id);statuses=receipts(payload,c.phone_id)
        except (ValueError,TypeError,AttributeError):raise HTTPException(400,'Invalid payload')
        app.state.inbox.put(batch);app.state.inbox.delivery(statuses)
        return {'received':True}
    return app
app=create_app()
