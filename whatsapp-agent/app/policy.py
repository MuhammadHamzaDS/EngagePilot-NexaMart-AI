from pathlib import Path
import re

def retrieve(question, directory='policies'):
    # Extractive retrieval only: never invent store policy. One file per topic.
    aliases={'return':'return refund exchange wapsi wapas', 'delivery':'delivery shipping dispatch courier', 'payment':'payment bank cod cash transfer', 'warranty':'warranty guarantee', 'privacy':'privacy data'}
    words=set(re.findall(r'\w+',question.lower()))
    ranked=[]
    for p in Path(directory).glob('*.txt'):
        txt=p.read_text(encoding='utf-8').strip()
        if not txt: continue
        for para in txt.split('\n\n'):
            terms=set(re.findall(r'\w+',p.stem.lower()+' '+aliases.get(p.stem.lower(),'')+' '+para.lower()))
            score=len(terms&words)+3*len(set(aliases.get(p.stem.lower(),'').split())&words)
            if score: ranked.append((score,p.stem,para))
    if not ranked: return 'No approved NexaMart policy found for that question. Type SUPPORT to create a support ticket.'
    _,title,para=max(ranked,key=lambda x:x[0]); return f'NexaMart policy ({title}):\n{para[:2500]}'
