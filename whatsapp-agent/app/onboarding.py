"""Stateful email-OTP signup/linking; NEVER ask for or accept a chat password."""
import re
from .store import StoreError

EMAIL = re.compile(r'^[^\s@]+@[^\s@]+\.[^\s@]+$')
KINDS = frozenset({'signup_name', 'signup_email', 'login_email', 'auth_otp', 'password_wait'})


def start(state, mode='REGISTER'):
    if mode == 'LINK':
        state['flow'] = {'kind': 'login_email', 'mode': 'LINK'}
        return 'Existing NexaMart account ko link karte hain. Apna registered email bata dein. Password ya verification code kisi aur ko na bhejein.'
    state['flow'] = {'kind': 'signup_name', 'mode': 'REGISTER'}
    return 'NexaMart WhatsApp signup shuru! Aapka poora naam kya hai? (STOP se cancel kar sakte hain.)'


def handle(store, sender, text, state):
    flow = state['flow']
    k = flow['kind']
    value = text.strip()
    low = value.casefold()
    if k == 'signup_name':
        if not 2 <= len(value) <= 150:
            return 'Please apna valid full name (2-150 characters) likhein.'
        flow.update(kind='signup_email', name=value)
        return 'Shukriya! Ab apna email address likhein. Is par 6-digit OTP bhejenge.'
    if k in ('signup_email', 'login_email'):
        if not EMAIL.fullmatch(value) or len(value)>254:
            return 'Valid email likhein, misal: customer@example.com.'
        mode = 'LINK' if k == 'login_email' else 'REGISTER'
        try:
            store.signup_start(sender, value, flow.get('name', ''), mode=mode)
        except StoreError as exc:
            if exc.status == 409:
                return ('Ye email pehle se registered ho sakta hai. STOP likh kar LOGIN karein.'
                        if mode=='REGISTER' else 'Ye WhatsApp number pehle se linked hai. MY ORDERS try karein.')
            if exc.status == 429:
                return 'OTP request abhi limited hai. Thora baad RESEND OTP karein.'
            return 'Email OTP send nahi ho saka. Email service aur backend connection check karein; dobara try karein.'
        flow.update(kind='auth_otp', email=value, mode=mode)
        return 'Email par 6-digit verification code bhej diya gaya. 5 minutes ke andar yahan OTP likhein. (RESEND ke liye STOP karke dobara start.)'
    if k == 'auth_otp':
        if not re.fullmatch(r'\d{6}', value):
            return 'Please email se mila 6-digit OTP likhein. Password chat mein kabhi na bhejein.'
        try:
            result = store.signup_verify(sender, value)
        except StoreError as exc:
            return ('Code ghalat, expired ya attempts zyada hain. Check karke dobara try karein.'
                    if exc.status in (400, 404, 429) else 'Verification service unavailable. Thori dair baad try karein.')
        if result.get('linked'):
            state.pop('flow',None)
            return '✅ Account verified aur WhatsApp se linked! Ab aapka website wala cart/orders yahan use ho sakta hai.'
        link = result.get('password_setup_url', '')
        if result.get('status') != 'password_required' or not link.startswith(('https://', 'http://127.0.0.1:', 'http://localhost:')):
            return 'Email verified, lekin secure password setup link abhi available nahi. Support se contact karein.'
        flow.update(kind='password_wait', password_url=link)
        return ('✅ Email verified! Website par bhi isi email se login karne ke liye apna PASSWORD sirf is secure form par set karein:\n'
                + link + '\n\nPassword WhatsApp chat mein MAT likhein. Form submit hone ke baad yahan DONE bhejein.')
    if k == 'password_wait':
        return ('Aapka secure password setup link:\n' + flow['password_url']
                + '\n\nForm complete karne ke baad DONE bhejein. Agar link expire ho gaya ho to STOP aur SIGNUP se dobara start karein. Password chat mein na bhejein.')
    return 'Please type STOP and start again.'
