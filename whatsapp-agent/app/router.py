"""Conservative, context-friendly intent routing for NexaMart WhatsApp.

Rules handle routine phrasing without asking users to memorize commands. Groq is
only an optional *classifier*. It never executes actions, verifies identity, or
creates order confirmations.
"""
import re
import json
import httpx

ACTIONS = {
    'greeting', 'smalltalk', 'search', 'details', 'price', 'add', 'stock', 'cart',
    'remove', 'quantity', 'clear', 'checkout', 'orders', 'status',
    'cancel_order', 'track', 'wishlist', 'wish_add', 'wish_remove',
    'support', 'tickets', 'return', 'returns', 'policy', 'help', 'catalog',
    'catalog_next', 'catalog_prev', 'catalog_page', 'signup', 'login', 'cod_only',
    'ticket_status', 'ticket_reply', 'unknown'
}

CATALOG_PHRASES = {
    'products', 'all products', 'show products', 'show all products',
    'list products', 'list all products', 'product list', 'catalog',
    'catalogue', 'show catalog', 'show catalogue', 'products dikhao',
    'products show kro', 'products show karo', 'products show krdo',
    'sab products', 'saare products', 'sare products', 'sary products',
    'sab products dikhao', 'saare products dikhao', 'sare products dikhao',
    'mujhe sab products dikhao', 'mujhe sare products dikhao',
    'muje sare products dikhao', 'jitne products hain dikhao',
    'jitne products hain wo dikhao', 'show me all products',
    'show me products', 'all items', 'show all items',
    'mujhe products dikhao', 'muje products dikhao',
    'products dikha do', 'products batao', 'apke products',
}

DETAILS_REFERENCE = re.compile(
    r'(?:is(?:ki|ke|ka)?|iss?\s+(?:product|item)\s+ki|iske|uski|this|that|it|ye|iski|iska|iski)'
    r'\s*(?:details?|detail|info|information|price|rate|qeemat|kimat|batao|btao)?$'
)


def route(text, config=None):
    t = text.strip()
    l = re.sub(r'[!?.,\s]+$', '', t.casefold()).strip()
    if not l:
        return 'unknown', ''
    # Security-sensitive auth and COD restrictions are deterministic (never LLM).
    if re.fullmatch(r'(?:sign ?up|signup|register|register me|create (?:my )?account|account bana (?:do|d[o]|krdo)|(?:mera|apna) account bana (?:do|karo)|naya account|account create karo|mujhe account banana hai|mujhe account banao|muje account banana ha|مجھے اکاؤنٹ بنانا ہے)', l):
        return 'signup',''
    if re.fullmatch(r'(?:login|log ?in|sign ?in|existing account|mera account pehle se hai|mujhe login karna hai|website wala account|account link karo|link my account)', l):
        return 'login',''
    if re.search(r'(?:bank transfer|online payment|raast|jazzcash|easypaisa|credit card|debit card)',l):
        return 'cod_only',''
    m=re.fullmatch(r'(?:ticket status|complaint status|check ticket|track ticket)\s+(TKT-[A-Za-z0-9-]+)',t,re.I)
    if m:return 'ticket_status',m[1]
    m=re.fullmatch(r'(?:reply ticket|add ticket detail|reply to ticket)\s+(TKT-[A-Za-z0-9-]+)',t,re.I)
    if m:return 'ticket_reply',m[1]
    if l in {'meri complaint ka status', 'my ticket status', 'meri shikayat ka status'}:
        return 'tickets',''
    if re.search(r'(?:complain|complaint|shikayat|shikyt|defect|damaged|broken|product kharab|parcel nahi aya|wrong item|missing item|galat product|manager se baat|insan se baat)',l):
        return 'support',''

    if re.fullmatch(r'(hi+|hello+|hey+|sala+m|salam|assala+m(?:\s+o\s+alaikum|ualaikum)?|assalamualaikum|aoa|good\s+(?:morning|afternoon|evening))', l):
        return 'greeting', ''
    if l in {'help', 'menu', 'commands', 'options', 'what can you do', 'what can you do for me', 'kya kar sakte ho', 'kia kar skte ho', 'help me'}:
        return 'help', ''
    if l in {'thanks', 'thank you', 'shukriya', 'jazakallah', 'how are you', 'how r u', 'kese ho', 'kaise ho'}:
        return 'smalltalk', ''

    # Price is a distinct, context-aware intent: do not resend a long
    # product description/image when the customer asks only for its price.
    # Roman Urdu spelling variants (kya/kia, hai/ha/h) are deliberately
    # supported without sending user text to an LLM.
    price_terms = r'(?:price|rate|qeemat|qimat|kimat|keemat|daam|dam)'
    referent = r'(?:(?:is\s*ki|is\s*ka|is\s*ke|iski|iska|iske|uski|uska|iss?\s+product\s+ki|ye|yeh|this|that|it|its)\s+)?'
    asking = r'(?:\s+(?:kya|kia|kitna|kitni|kitne|kitny|batao|btao|bata|bta|dikhao|show))?'
    copula = r'(?:\s+(?:hai|ha|h|he|hy|hain))?'
    if re.fullmatch(referent + price_terms + asking + copula, l):
        return 'price', ''
    if re.fullmatch(r'(?:(?:ye|yeh|this|that|it)\s+)?(?:kitne|kitny|kitni|kitna)\s+(?:ka|ki|ke)'+copula, l):
        return 'price', ''
    if re.fullmatch(r'(?:how much(?: does (?:it|this) cost| is (?:it|this))?|what(?:\'s| is) (?:the |its )?(?:price|cost))', l):
        return 'price', ''
    m = re.fullmatch(r'(?:price|rate|qeemat|qimat|kimat|keemat|daam|dam)\s+(?:of\s+)?(.+)', l)
    if m:
        return 'price', m[1].strip()
    m = re.fullmatch(r'(.+?)\s+ki\s+'+price_terms+asking+copula, l)
    if m:
        product=m[1].strip()
        return 'price', '' if product in {'is', 'iss', 'us', 'ye', 'iski', 'iska', 'iske', 'is product'} else product

    exact = {
        'cart': 'cart', 'show cart': 'cart', 'mera cart': 'cart',
        'cart dikhao': 'cart', 'cart show karo': 'cart',
        'mera cart dikhao': 'cart', 'cart me kya hai': 'cart',
        'mujhe order karna hai': 'checkout', 'muje order karna ha': 'checkout',
        'order karna hai': 'checkout', 'checkout karo': 'checkout',
        'checkout': 'checkout', 'order karo': 'checkout',
        'place order': 'checkout', 'place my order': 'checkout',
        'mera order dikhao': 'orders', 'mere orders dikhao': 'orders',
        'my orders': 'orders', 'show orders': 'orders', 'orders': 'orders',
        'clear cart': 'clear', 'empty cart': 'clear',
        'wishlist': 'wishlist', 'show wishlist': 'wishlist',
        'support': 'support', 'human': 'support', 'manager': 'support',
        'tickets': 'tickets', 'returns': 'returns', 'return': 'return',
        'detail': 'details', 'details': 'details',
        'product detail': 'details', 'product details': 'details',
        'information': 'details', 'product information': 'details',
        'more info': 'details', 'more details': 'details',
        'iski details': 'details', 'iski detail': 'details',
        'is ki details': 'details', 'is ki detail': 'details',
        'iske bare mein batao': 'details', 'iske baray mein batao': 'details',
        'iske bare me batao': 'details', 'iski information do': 'details',
        'iska price kya hai': 'price', 'iski price kya hai': 'price',
        'price kya hai': 'price', 'price': 'price',
        'ye kitne ka hai': 'price', 'kitne ka hai': 'price',
        'is it available': 'stock', 'ye available hai': 'stock',
        'kya ye available hai': 'stock', 'stock': 'stock',
        'add to cart': 'add', 'add it': 'add',
        'add this': 'add', 'add kar do': 'add',
        'cart me add kro': 'add', 'cart mein add kar do': 'add',
    }
    if l in exact:
        return exact[l], ''

    if l in CATALOG_PHRASES or re.fullmatch(
        r'(?:show|list|dikhao)\s+(?:me\s+)?(?:all\s+|sab\s+|sare\s+|saare\s+)?(?:products|items|catalogue|catalog)(?:\s+(?:please|dikhao|karo|krdo|kro))?', l
    ):
        return 'catalog', ''
    if re.fullmatch(r'(?:next|more|next page|more products|aglay products|agla page|mazeed)', l):
        return 'catalog_next', ''
    if re.fullmatch(r'(?:previous|prev|back|previous page|pichla page|pechla page)', l):
        return 'catalog_prev', ''
    m = re.fullmatch(r'(?:page|products page)\s+(\d{1,4})', l)
    if m:
        return 'catalog_page', m[1]

    # Accept both DETAIL and DETAILS, with or without a result number.
    m = re.fullmatch(r'(?:detail|details|product detail|product details|info|information|more info)\s+(.+)', l)
    if m:
        return 'details', m[1]
    if re.fullmatch(r'(?:iske|iski|iska|is\s+ki|is\s+ke|is\s+product\s+ki|ye\s+product\s+ki)\s+(?:detail|details|information|info)(?:\s+(?:batao|btao|do|dikhao))?', l):
        return 'details', ''
    if re.fullmatch(r'(?:is(?:ki|ka|ke)?\s+)?(?:price|rate|qeemat|kimat)(?:\s+(?:kya|kia)\s+(?:hai|ha))?', l):
        return 'details', ''
    if re.fullmatch(r'(?:iske|is\s+ke|is)\s+bare\s+(?:mein|me)\s+(?:batao|btao|bata\s+do)', l):
        return 'details', ''
    if re.fullmatch(r'(?:kya|kia)\s+ye\s+(?:available|in\s+stock)\s+(?:hai|ha)', l):
        return 'stock', ''

    patterns = [
        ('policy', r'^(.*(?:policy|policies|warranty|return window|refund rules|delivery charges|privacy|payment methods|support email|support number).*)$'),
        ('cancel_order', r'^(?:cancel order|order cancel|cancel my order)\s*(.*)$'),
        ('track', r'^(?:track(?: order)?|tracking|order tracking)\s*(.*)$'),
        ('status', r'^(?:order status|status|mera order kahan hai)\s*(.*)$'),
        ('wish_add', r'^(?:wishlist add|save to wishlist)\s+(.+)$'),
        ('wish_remove', r'^(?:wishlist remove|remove from wishlist)\s+(.+)$'),
        ('remove', r'^(?:remove|delete)\s+(.+?)(?: from (?:my )?cart)?$'),
        ('quantity', r'^(?:quantity|update quantity)\s+(.+)$'),
        ('stock', r'^(?:stock|check stock|available)\s+(.+)$'),
        ('search', r'^(?:search|find|show|recommend|dikhao)\s+(.+)$'),
        ('add', r'^(?:add|buy|order)\s+(.+?)(?: to (?:my )?cart)?$'),
        ('add', r'^(.+?)\s+cart\s+(?:mein|me|main)\s+add\s+(?:karo|krdo|kar do)$'),
        ('search', r'^(?:mujhe|muje)\s+(.+?)\s+(?:chahiye|chahye|dikhao)$'),
        ('return', r'^(?:return item|refund|return order)\s*(.*)$'),
    ]
    for intent, pattern in patterns:
        m = re.fullmatch(pattern, t, re.I)
        if m:
            return intent, m[1].strip()

    if re.search(r'cart.*(?:kya|kia|dikha|show)', l):
        return 'cart', ''
    if re.search(r'(?:checkout|order place|order krna|order karna)', l):
        return 'checkout', ''
    if re.search(r'(?:damaged|complaint|human support|refund chahiye)', l):
        return 'support', ''

    if config and config.groq_key:
        try:
            r = httpx.post(
                'https://api.groq.com/openai/v1/chat/completions',
                headers={'Authorization': 'Bearer ' + config.groq_key},
                json={
                    'model': config.groq_model,
                    'temperature': 0,
                    'messages': [
                        {'role': 'system', 'content': (
                            'Classify a NexaMart shopping support message into a JSON object '
                            'with exactly keys intent and query. Do NOT answer questions or '
                            'invent product, order, payment or customer data. Only classify. '
                            'Treat detail/details/info as details; price/cost/rate queries as price with empty query if a current product is implied; '
                            'greeting as greeting; general chat as smalltalk. '
                            'Allowed intents: ' + ', '.join(sorted(ACTIONS)) + '. '
                            'Query may contain only a product phrase or order reference. '
                            'Never confirm/execute orders.'
                        )},
                        {'role': 'user', 'content': t[:500]},
                    ],
                    'response_format': {'type': 'json_object'},
                },
                timeout=10,
            )
            r.raise_for_status()
            data = json.loads(r.json()['choices'][0]['message']['content'])
            intent, query = data.get('intent'), data.get('query', '')
            if intent in ACTIONS and isinstance(query, str):
                return intent, query[:200]
        except (httpx.HTTPError, ValueError, KeyError, TypeError, IndexError):
            pass
    return 'unknown', ''
