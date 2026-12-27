import hashlib,hmac,re,httpx

def signed(raw,signature,secret):
    if not secret or not isinstance(signature,str):return False
    expected='sha256='+hmac.new(secret.encode(),raw,hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected,signature)

def events(payload,phone_id):
    if not isinstance(payload,dict) or payload.get('object')!='whatsapp_business_account':return []
    result=[]
    for entry in payload.get('entry',[]):
        for change in entry.get('changes',[]):
            if change.get('field')!='messages':continue
            v=change.get('value',{})
            if str(v.get('metadata',{}).get('phone_number_id'))!=phone_id:continue
            for m in v.get('messages',[]):
                i=m.get('id');sender=m.get('from');body=None
                if not isinstance(i,str) or not 1<=len(i)<=512 or not isinstance(sender,str) or not re.fullmatch(r'[0-9]{5,32}',sender):continue
                if m.get('type')=='text':body=m.get('text',{}).get('body')
                elif m.get('type')=='interactive':
                    a=m.get('interactive',{});body=a.get('button_reply',{}).get('id') or a.get('list_reply',{}).get('id')
                if not isinstance(body,str):body='[UNSUPPORTED_MESSAGE]'
                if body.startswith('[ZP_AUDIO:'):
                    body='[UNSUPPORTED_MESSAGE]'
                if m.get('type')=='audio':
                    audio=m.get('audio')
                    mid=audio.get('id') if isinstance(audio,dict) else None
                    if isinstance(mid,str) and re.fullmatch('[0-9]{1,40}',mid):
                        body='[ZP_AUDIO:'+mid+']'
                result.append((i,sender,body[:4000]))
    return result

def receipts(payload,phone_id):
    out=[]
    if not isinstance(payload,dict) or payload.get('object')!='whatsapp_business_account':return out
    for entry in payload.get('entry',[]):
        for change in entry.get('changes',[]):
            v=change.get('value',{})
            if change.get('field')!='messages' or str(v.get('metadata',{}).get('phone_number_id'))!=phone_id:continue
            for r in v.get('statuses',[]):
                i=r.get('id');status=r.get('status')
                if isinstance(i,str) and 1<=len(i)<=512 and status in ('sent','delivered','read','failed'):out.append((i,status))
    return out

class WhatsApp:
    def __init__(self,c,transport=None):
        self.client=httpx.Client(base_url='https://graph.facebook.com/'+c.graph_version+'/',headers={'Authorization':'Bearer '+c.wa_token},timeout=15,transport=transport)
        self.phone_id=c.phone_id
    def send(self,sender,text):
        # One response per inbound message; never truncate a confirmation code silently.
        if len(text)>3900:text=text[:3500]+'\n[Response shortened. Type STOP or contact support if details are missing.]'
        payload={'messaging_product':'whatsapp','recipient_type':'individual','to':sender,'type':'text','text':{'preview_url':False,'body':text}}
        # A button ID is the exact already-issued confirmation command, never a model-generated authorization.
        m=re.search(r'Type CONFIRM ORDER ([A-F0-9]{8}) to place this exact order',text)
        if text.startswith('FINAL ORDER SUMMARY') and m and len(text)<=1024:
            payload.pop('text');payload.update(type='interactive',interactive={'type':'button','body':{'text':text},'action':{'buttons':[{'type':'reply','reply':{'id':'CONFIRM ORDER '+m[1],'title':'Confirm order'}},{'type':'reply','reply':{'id':'EDIT ADDRESS','title':'Edit address'}},{'type':'reply','reply':{'id':'STOP','title':'Cancel checkout'}}]}})
        r=self.client.post(self.phone_id+'/messages',json=payload)
        r.raise_for_status();return r.json()['messages'][0]['id']
    def send_image(self, sender, image_url, caption=""):
        """Send a public HTTPS product image to WhatsApp."""
        from urllib.parse import urlsplit

        parsed = urlsplit(image_url)

        if parsed.scheme != "https" or not parsed.hostname:
            raise ValueError("Image URL must be public HTTPS")

        if parsed.username or parsed.password or parsed.fragment:
            raise ValueError("Invalid image URL")

        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": sender,
            "type": "image",
            "image": {
                "link": image_url,
            },
        }

        if caption:
            payload["image"]["caption"] = caption[:1024]

        r = self.client.post(
            self.phone_id + "/messages",
            json=payload,
        )
        r.raise_for_status()
        return r.json()["messages"][0]["id"]

    def send_template(self,sender,template,language,order_number,update):
        r=self.client.post(self.phone_id+'/messages',json={'messaging_product':'whatsapp','to':sender,'type':'template','template':{'name':template,'language':{'code':language},'components':[{'type':'body','parameters':[{'type':'text','text':order_number},{'type':'text','text':update}]}]}})
        r.raise_for_status();return r.json()['messages'][0]['id']
    def close(self):self.client.close()
