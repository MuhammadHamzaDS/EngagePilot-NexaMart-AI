"""Local, read-only WhatsApp voice queries. Do not log media URLs or speech."""
import io, re, logging, os, time
from dataclasses import replace
from functools import lru_cache
from pathlib import Path
import httpx
from .router import route
from .language import normalize

LIMIT = 8 * 1024 * 1024
SECONDS = 60
MARK = '[ZP_AUDIO:'
ASK = 'Voice par search, prices aur order status pooch sakte hain. Cart, account ya order changes ke liye text bhejein.'
RETRY = 'Voice note samajh nahi aaya. 60 seconds se chhoti clear recording ya text bhejein.'
ALLOWED = {'help','greeting','smalltalk','search','stock','price','details','catalog','catalog_next','catalog_prev','catalog_page','cart','orders','status','track','policy','cod_only'}

def fetch(wa, media_id):
    if not re.fullmatch('[0-9]{1,40}', media_id):
        raise ValueError()
    r=wa.client.get(media_id, params={'phone_number_id':wa.phone_id},follow_redirects=False)
    r.raise_for_status()
    meta=r.json()
    if not str(meta.get('mime_type','')).lower().startswith('audio/') or int(meta.get('file_size') or 0)>LIMIT:
        raise ValueError()
    url=httpx.URL(meta['url'])
    if (url.scheme!='https' or url.host not in {'lookaside.fbsbx.com','lookaside.facebook.com'} or
        url.port not in (None,443) or url.userinfo or url.fragment):
        raise ValueError()
    buf=bytearray()
    end=time.monotonic()+30
    with wa.client.stream('GET',url,follow_redirects=False,timeout=15) as res:
        res.raise_for_status()
        if int(res.headers.get('content-length',0))>LIMIT: raise ValueError()
        for chunk in res.iter_bytes(chunk_size=32768):
            if len(buf)+len(chunk)>LIMIT or time.monotonic()>end: raise ValueError()
            buf.extend(chunk)
    if not buf: raise ValueError()
    return bytes(buf)

@lru_cache(maxsize=1)
def model():
    from faster_whisper import WhisperModel
    folder=Path(os.environ['LOCALAPPDATA'])/'Zarposh'/'AI-Models'/'Whisper'
    return WhisperModel('small',device='cpu',compute_type='int8',cpu_threads=4,num_workers=1,download_root=str(folder),local_files_only=True)

def transcribe(data):
    import av, numpy as np
    # Restrict input to self-contained audio containers, no network playlists.
    if data.startswith(b'OggS'): fmt='ogg'
    elif data.startswith(b'RIFF'): fmt='wav'
    elif data[4:8]==b'ftyp': fmt='mov'
    elif data.startswith(b'ID3') or data[:1]==b'\xff': fmt='mp3'
    else: raise ValueError()
    parts=[]
    n=0
    with av.open(io.BytesIO(data),format=fmt,options={'protocol_whitelist':'pipe'}) as audio:
        if not audio.streams.audio or audio.streams.video: raise ValueError()
        conv=av.AudioResampler(format='flt',layout='mono',rate=16000)
        for frame in audio.decode(audio=0):
            for f in conv.resample(frame):
                n+=f.samples
                if n>SECONDS*16000: raise ValueError()
                parts.append(f.to_ndarray().reshape(-1))
    if n<4800: return ''
    segments,_=model().transcribe(np.concatenate(parts),beam_size=3,vad_filter=True,condition_on_previous_text=False)
    return ' '.join(s.text.strip() for s in segments if s.no_speech_prob<0.75).strip()

def clean(text):
    t=text.strip(' .،!؟?۔').casefold()
    for a,b in [('بلیک','black'),('کالا','black'),('سفید','white'),('کرتے','kurta'),('کرتا','kurta'),('کُرتا','kurta'),('شلوار','shalwar'),('قمیض','kameez'),('دکھائیں','dikhao'),('دکھا دیں','dikhao'),('کا','ka')]:
        t=re.sub(r'(?<!\w)'+a+r'(?!\w)',b,t)
    t=normalize(t)
    t=re.sub(r'^(?:assalamualaikum|assalam o alaikum|salam|hello|bhai)[ ،,]+','',t)
    t=re.sub(r'\b(black|white) (?:color |کلر )?ka ',r'\1 ',t)
    if re.fullmatch(r'(?:mujhe |muje |show me |show )?(?:black |white )?kurta(?: dikhao| chahiye)?',t):
        return 'search '+('black ' if 'black' in t else 'white ' if 'white' in t else '')+'kurta'
    return t

def voice_reply(wa,engine,event,state):
    if state.get('flow'):
        return 'Pehle current step text mein complete karein. Password ya OTP voice mein na bhejein.'
    started=time.monotonic()
    stage='media'
    try:
        data=fetch(wa,event['body'][len(MARK):-1])
        stage='speech'
        text=transcribe(data)
        if not text or len(text)>500: return RETRY
        stage='routing'
        q=clean(text)
        cfg=replace(engine.config,groq_key='',groq_model='')
        intent,_=route(normalize(q),cfg)
        if intent=='unknown': return 'Thora short bol kar try karein, jaise "Mujhe black kurta dikhao" ya "Show products".'
        if intent not in ALLOWED or q.startswith('link '): return ASK
        stage='reply'
        from .engine import Engine
        answer=Engine(engine.store,cfg).reply(event['sender'],q,state)
        logging.info('Voice processed in %.1f seconds',time.monotonic()-started)
        return answer
    except Exception as e:
        logging.warning('Voice error at %s (%s, HTTP %s)',stage,type(e).__name__,getattr(getattr(e,'response',None),'status_code','-'))
        return RETRY if stage=='speech' else 'Voice request process nahi ho saki. Text message bhejein.'
