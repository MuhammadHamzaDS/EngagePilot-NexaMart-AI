"""Offline normalization of common English, Roman Urdu, and Urdu-script requests.

Unknown/complex requests use optional Groq allowlisted classification; never
send OTP, password, identity, address or support flow slots to a third party.
"""
import re

URDU_MAP = {
    'مجھے': 'mujhe', 'مجھ کو':'mujhe', 'میرے':'mere','میرا':'mera','میری':'meri',
    'دکھاؤ':'dikhao','دکھاو':'dikhao','دکھا دو':'dikhao', 'چاہیے':'chahiye',
    'چاہیئے':'chahiye','ہیڈفون':'headphones','جوتے':'shoes','جوتا':'shoe',
    'کارٹ':'cart','میں':'mein','ڈال دو':'add karo','شامل کرو':'add karo',
    'آرڈر':'order','کہاں':'kahan','ہے':'hai','ہیں':'hain','کیا':'kya',
    'شکایت':'complaint', 'درج کرو':'register karo','خراب':'damaged',
    'ٹوٹا':'damaged','غلط':'wrong','آیا':'aya','نہیں':'nahi',
    'اکاؤنٹ':'account', 'بناؤ':'banao','بنا دو':'banao',
    'لاگ ان':'login','رجسٹر':'register','ای میل':'email',
    'قیمت':'price','کتنی':'kitni','کتنا':'kitna','واپس':'return',
    'کیش آن ڈیلیوری':'cash on delivery', 'سلام':'salam', 'السلام علیکم':'assalamualaikum',
    'پروڈکٹس':'products','سب':'sab','بتاؤ':'batao','اس':'is','کی':'ki',
    'مدد':'help','ٹکٹ':'ticket','سٹیٹس':'status',
}

def normalize(text):
    result = text.strip()
    # Longest-first replacement avoids partially replacing Urdu compound terms.
    for source,target in sorted(URDU_MAP.items(),key=lambda kv:-len(kv[0])):
        result=result.replace(source,target)
    return re.sub(r'\s+', ' ', result).strip()

def language_of(text):
    if re.search('[\u0600-\u06FF]',text):return 'ur'
    if re.search(r'\b(?:mujhe|muje|mera|meri|bhai|karo|karna|chahiye|kia|kya|hain|ha|hai|dikhao|salam|acha|yr|yr|krdo)\b',text.casefold()):return 'roman'
    return 'en'

MESSAGES = {
  'only_cod': {
    'en':'NexaMart WhatsApp checkout currently supports Cash on Delivery only. Online/bank transfers are not available here.',
    'roman':'NexaMart WhatsApp par abhi sirf Cash on Delivery (COD) hai. Bank/online payment available nahi.',
    'ur':'نیکسامارٹ واٹس ایپ پر فی الحال صرف کیش آن ڈیلیوری (COD) دستیاب ہے۔ بینک یا آن لائن ادائیگی نہیں۔',
  },
  'signup': {
    'en':'You can create a NexaMart account here. Please tell me your full name. Your email will be verified with an OTP.',
    'roman':'NexaMart ka account WhatsApp se banayenge. Aapka poora naam kya hai? Email par OTP bhi verify hoga.',
    'ur':'آپ واٹس ایپ سے نیکسامارٹ اکاؤنٹ بنا سکتے ہیں۔ اپنا پورا نام بتائیں، پھر ای میل پر OTP بھیجیں گے۔',
  },
  'complaint': {
    'en':'I can create an order complaint and save a support ticket in NexaMart. First, select the affected order.',
    'roman':'Main aapki complaint ka ticket NexaMart mein save karunga. Pehle relevant order select karein.',
    'ur':'میں آپ کی شکایت کا ٹکٹ نیکسامارٹ میں محفوظ کروں گا۔ پہلے متعلقہ آرڈر منتخب کریں۔',
  },
}

def msg(key,lang):return MESSAGES[key].get(lang,MESSAGES[key]['roman'])
