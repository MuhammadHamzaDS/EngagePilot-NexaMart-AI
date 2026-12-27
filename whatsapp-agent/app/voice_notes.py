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

def _fetch(wa, media_id):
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

def transcribe(data,language=None):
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
    segments,_=model().transcribe(np.concatenate(parts),beam_size=4,language=language,vad_filter=True,condition_on_previous_text=False)
    return ' '.join(s.text.strip() for s in segments if s.no_speech_prob<0.75).strip()

def _old_clean(text):
    t=text.strip(' .،!؟?۔').casefold()
    for a,b in [('بلیک','black'),('کالا','black'),('سفید','white'),('کرتے','kurta'),('کرتا','kurta'),('کُرتا','kurta'),('شلوار','shalwar'),('قمیض','kameez'),('دکھائیں','dikhao'),('دکھا دیں','dikhao'),('کا','ka')]:
        t=re.sub(r'(?<!\w)'+a+r'(?!\w)',b,t)
    t=normalize(t)
    t=re.sub(r'^(?:assalamualaikum|assalam o alaikum|salam|hello|bhai)[ ،,]+','',t)
    t=re.sub(r'\b(black|white) (?:color |کلر )?ka ',r'\1 ',t)
    if re.fullmatch(r'(?:mujhe |muje |show me |show )?(?:black |white )?kurta(?: dikhao| chahiye)?',t):
        return 'search '+('black ' if 'black' in t else 'white ' if 'white' in t else '')+'kurta'
    return t

from copy import deepcopy
import unicodedata

def code(exc):
    return getattr(getattr(exc,'response',None),'status_code',None) or getattr(exc,'status',None) or '-'

def fetch(wa,mid):
    try:
        return _fetch(wa,mid)
    except (httpx.TimeoutException,httpx.NetworkError,httpx.HTTPStatusError) as e:
        if isinstance(e,httpx.HTTPStatusError) and code(e) not in (404,408,500,502,503,504):raise
        logging.warning('VOICE retry media HTTP=%s',code(e))
        time.sleep(.6)
        return _fetch(wa,mid)

GROUPS={
'black':'black blaik blak blek blick kala kaala kali kaali بلیک کالا کالی ब्लैक ब्लेक काला काली',
'white':'white safed safaid سفید وائٹ सफेद वाइट व्हाइट',
'kurta':'kurta kurtaa kurte kurtay kurtas kurtha qurta کرتا کرتہ کُرتا کرتے کرتوں کڑتا कुर्ता कुरता कुर्ते करते करता',
'shalwar':'shalwar salwar شلوار सलवार',
'kameez':'kameez kamiz قمیض کمیز कमीज कमीज़',
'shirt':'shirt shirts شرٹ शर्ट',
'jeans':'jeans جینز जीन्स जींस',
'shoes':'shoes جوتے شوز जूते',
'waistcoat':'waistcoat واسکٹ',
'suit':'suit سوٹ सूट',
'price':'price rate قیمت پرائس कीमत प्राइस',
'stock':'stock سٹاک اسٹاک स्टॉक',
}
VOCAB={word:k for k,words in GROUPS.items() for word in words.split()}
FILL=set('मुझे mujhe mujhay muje mujhy mujh ko me please plz bhai jan ji mujhy show find search a the for i want see need to color colour ka wala walay ke ki dikhao dekhao dikha dekha do dein den dikhaen dikhayen dikhaao dikhana dikhaye dikhaie dikhaein chahiye chahie batao kya hai mujhay mujhe ek aik mujhy mjhe مجھے مجھ کو مہربانی دکھائیں دکھائے دکھائیے دکھایں دکھاو دکھاؤ دکھا دیکھاؤ دیکھاو دیکھنا دو دیں دینا دیجیے دکھانا بتائیں بتاؤ کیا ہے چاہیے ایک کلر کا کی کے والا بھائی پلیز مجھے दिखाओ दिखाना दिखा दिखायें दिखाएं दो दीजिए चाहिए एक कलर का की वाला प्लीज भाई क्या है बताओ'.split())

def catalog_request(text):
    s=unicodedata.normalize('NFKC',text).casefold()
    s=re.sub(r'[\u064b-\u065f\u0640\u200b-\u200f]','',s)
    s=re.sub(r'[,،.!?؟۔।:;\s]+',' ',s).strip()
    tokens=s.split()
    for width in range(1,len(tokens)//2+1):
        if tokens==tokens[:width]* (len(tokens)//width):
            s=' '.join(tokens[:width])
            break
    s=normalize(s)
    s=re.sub(r'^(?:hey|hi|hello|bhai|assalamualaikum) ','',s)
    s=re.sub(r'^(?:please |kindly )?(?:(?:can|could|would) you )?(?:please )?','',s)
    s=re.sub(r' (?:please|now|thanks|thank you|bhai)$','',s)
    return bool(re.fullmatch(
        r'(?:(?:show|list|display|send|شو)(?: (?:me|می))? |(?:mujhe|muje|mujhay|مجھے) )?'
        r'(?:(?:all|sab|sare|saare|sary|tamam|سارے|تمام|آل) )?'
        r'(?:(?:the|your|available|apne|اپنے) )?'
        r'(?:products?|items?|catalogue|catalog|پروڈکٹ|پراڈکٹس|پراڈکٹ)'
        r'(?: (?:list|dikhao|dekhao|dikha do|dikha dein|show karo|دکھائیں|دکھا دیں))?',s
    )) or bool(re.fullmatch(r'(?:मुझे )?(?:सारे |सभी |सब )?(?:प्रोडक्ट्स|प्रोडक्ट|आइटम)(?: दिखाओ| दिखा दो)?',s))

def clean(text):
    if catalog_request(text):return "show products"
    t=unicodedata.normalize('NFKC',text).casefold()
    t=re.sub(r'[\u064b-\u065f\u0640\u200b-\u200f]','',t)
    t=re.sub(r'[؟،۔।!?.,:;،]',' ',t)
    t=re.sub(r'\s+',' ',t).strip()
    t=re.sub(r'^(?:السلام علیکم|assalamualaikum|assalam o alaikum|salam|hello|hi) ','',t)
    words=[VOCAB.get(x,x) for x in t.split() if x not in FILL]
    modes=[x for x in words if x in ('price','stock')]
    terms=[x for x in words if x not in modes]
    if (len(modes)<=1 and 1<=len(terms)<=4 and
        all(x in GROUPS for x in terms) and any(x not in ('black','white') for x in terms)):
        return (modes or ['search'])[0]+' '+' '.join(terms)
    return _old_clean(text)

def classify(text,cfg):
    query=clean(text)
    return query,route(normalize(query),cfg)[0]

def public_lookup(store,q):
    # Only public catalog data for simple, allowlisted product searches.
    if not q.startswith('search '):return None
    words=q.split()[1:]
    if not words or not all(w in GROUPS for w in words):return None
    lines=[]
    for p in store.catalog():
        name=str(p.get('name','')).strip()
        if all(w in name.casefold().split() for w in words):
            price=p.get('final_price') or p.get('discount_price') or p.get('price')
            lines.append(name+(' — Rs. '+str(price) if price else ''))
            if len(lines)==4:break
    return '\n'.join(lines) or None

def voice_reply(wa,engine,event,state):
    if state.get('flow'):
        return 'Pehle current step text mein complete karein. Password ya OTP voice mein na bhejein.'
    logging.info('VOICE note received')
    stage='media'
    started=time.monotonic()
    try:
        data=fetch(wa,event['body'][len(MARK):-1])
        stage='speech'
        text=transcribe(data)
        if not text or len(text)>500:return RETRY
        stage='routing'
        cfg=replace(engine.config,groq_key='',groq_model='')
        q,intent=classify(text,cfg)
        logging.info('VOICE first intent=%s',intent)
        if intent=='unknown':
            stage='speech'
            second=transcribe(data,language='ur')
            if second and len(second)<=500:
                stage='routing'
                q,intent=classify(second,cfg)
                logging.info('VOICE Urdu retry intent=%s',intent)
        if intent=='unknown':
            return 'Product samajh nahi aaya. Naam text mein bhej dein, jaise Black Kurta.'
        if intent not in ALLOWED or q.startswith('link '):return ASK
        stage='reply'
        from .engine import Engine
        trial=deepcopy(state)
        try:
            answer=Engine(engine.store,cfg).reply(event['sender'],q,trial)
        except Exception as exc:
            logging.warning('VOICE agent error=%s HTTP=%s',type(exc).__name__,code(exc))
            if intent=='search':
                stage='catalog'
                fallback=public_lookup(engine.store,q)
                if fallback:return fallback+'\nFull details ke liye product ka naam text mein bhejein.'
            raise
        state.clear()
        state.update(trial)
        logging.info('VOICE reply ready intent=%s in %.1fs',intent,time.monotonic()-started)
        return answer
    except Exception as exc:
        logging.warning('VOICE stage=%s error=%s HTTP=%s',stage,type(exc).__name__,code(exc))
        if stage=='media': return 'Voice note download nahi hua. Dobara bhejein ya text karein.'
        if stage=='speech':return RETRY
        return 'Agent se jawab nahi mila. Product ka naam text mein bhej dein.'
