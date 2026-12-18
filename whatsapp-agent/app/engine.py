import re, uuid
from urllib.parse import urlsplit, quote as urlquote
from decimal import Decimal
from .store import StoreError
from .router import route
from .policy import retrieve
from .language import normalize, language_of, msg
from . import onboarding
from .complaints import classify

HELP=('NexaMart Help 🛍️\n'
      'Shopping: show products, search headphones, details 1, stock headphones\n'
      'Browse: next, previous, page 2\n'
      'Cart: add 1, show cart, quantity 1 2, remove 1, clear cart\n'
      'Orders: checkout, my orders, track ORDER-ID, cancel order ORDER-ID\n'
      'Support: complaint, support, tickets, returns\n'
      'Account: signup, login (email OTP). Payment: Cash on Delivery only.\n'
      'Aap normal Roman Urdu ya English mein bhi baat kar sakte hain.\n'
      'Shopping/cart/order actions ke liye apna NexaMart account link karna hoga.')
GREETING=('Assalam-o-Alaikum! 👋 NexaMart mein khush aamdeed.\n'
          'Main aapki shopping aur customer support mein help kar sakta hoon. '
          'Aap products dekhna chahenge, kisi product ki information, ya apna order check karna hai?\n'
          'Chahein to HELP likh kar examples dekh sakte hain.')
SMALLTALK='Shukriya! Main aapki NexaMart shopping mein help karne ke liye yahan hoon. Aaj kya dekhna chahenge?'
FIELDS=[('recipient_name','Aapka full name?'),('city','Aapki city?'),('address_line_1','Complete delivery address (house, street, area)?'),('address_line_2','Landmark / additional address? Type SKIP if none.'),('province','Province?'),('postal_code','Postal code? Type SKIP if unavailable.'),('country','Country?'),('phone_number','Delivery phone number? Type SAME for current WhatsApp number.')]

def choose(t,items):
    if t.isdecimal() and 1<=int(t)<=len(items):return items[int(t)-1]
    return None

def listing(items, render):return '\n'.join(f'{i}. {render(x)}' for i,x in enumerate(items,1))

def money(v):return 'PKR '+str(v)
def cart_text(c):
    return ('Your cart:\n'+listing(c['lines'],lambda x:f"{x['product_title']} {x.get('variant_title') or ''} × {x['quantity']} — {money(x['line_total'])}")+'\nSubtotal: '+money(c['subtotal_amount'])) if c['lines'] else 'Your cart is empty.'

def order_text(o):return f"{o['order_name']} — {o['fulfillment_status']} | {money(o['total_amount'])} | payment: {o['financial_status']}"

def products_flat(rows):
    out=[]
    for p in rows:
        if p.get('variants'):
            for v in p['variants']:
                out.append({'id':v['id'],'title':p['title']+' — '+v['title'],'price':v['price']['amount'],'available':v['available'],'product_id':p['id'],'description':p.get('description',''),'image':(p.get('image') or {}).get('url','')})
        else:out.append({'id':p['id'],'title':p['title'],'price':p['price']['minimum'],'available':p['available'],'product_id':p['id'],'description':p.get('description',''),'image':(p.get('image') or {}).get('url','')})
    return out[:20]

CATALOG_PAGE_SIZE = 8

def _public_catalog_row(p, origin):
    """Adapt Django public ProductSerializer to the agent's product display model."""
    if not isinstance(p,dict) or p.get('id') is None or not p.get('name'):
        return None
    images=p.get('images') or []
    primary=next((img for img in images if img.get('is_primary')), None) or (images[0] if images else {})
    source=str(primary.get('image') or '')
    parsed=urlsplit(source)
    local=urlsplit(origin)
    image=(parsed.path if parsed.path.startswith('/media/products/') and (not parsed.netloc or (parsed.scheme,parsed.netloc)==(local.scheme,local.netloc)) else '')
    product_id='product:'+str(p['id'])
    return {'id':product_id,'product_id':product_id,'title':str(p['name']),
            'price':str(p.get('final_price') or p.get('discount_price') or p.get('price') or '0'),
            'available':bool(p.get('in_stock')),'description':str(p.get('description') or '')[:1800],
            'image':image,'sku':str(p.get('sku') or ''),'catalog_product':True}

class Engine:
    def __init__(self,store,config):self.store=store;self.config=config
    def catalog_page(self,state,page):
        rows=state.get('catalog')
        if rows is None:
            return 'Type SHOW PRODUCTS first to load the latest NexaMart catalog.'
        if not rows:
            return 'No published products found on NexaMart.'
        total=len(rows)
        pages=(total+CATALOG_PAGE_SIZE-1)//CATALOG_PAGE_SIZE
        if page<0 or page>=pages:
            return f'Page not available. Choose PAGE 1 to PAGE {pages}.'
        start=page*CATALOG_PAGE_SIZE
        visible=rows[start:start+CATALOG_PAGE_SIZE]
        state['catalog_page']=page
        state['products']=visible  # DETAILS 1 and ADD 1 refer to current page only.
        state.pop('selected_product',None)  # Avoid using a stale product on another page.
        msg=[f'NexaMart products ({total} total) — page {page+1}/{pages}']
        for i,item in enumerate(visible,1):
            msg.append(f"{i}. {item['title']} — {money(item['price'])} ({'in stock' if item['available'] else 'out of stock'})")
        if page<pages-1:msg.append('Type NEXT for more products.')
        if page>0:msg.append('Type PREVIOUS to go back.')
        msg.append('Type DETAILS 1 for photo/info or ADD 1 for cart (number on THIS page).')
        msg.append('Type PAGE 2 to jump to another page. Use SHOW PRODUCTS to refresh.')
        return '\n'.join(msg)

    def reply(self,sender,text,state):
        original=text.strip()
        t=normalize(original); l=t.casefold()
        state['language']=language_of(original) if original else state.get('language','roman')
        if not t:return 'Please send a text message.'
        if l.startswith('link '):
            try:
                ok=self.store.bind(sender,t.split(maxsplit=1)[1]); state.clear(); return 'Account linked successfully! Ab aap shopping cart, checkout aur orders use kar sakte hain. Kya dekhna chahenge?' if ok else 'Link failed. Generate a fresh code in your NexaMart account.'
            except StoreError:return 'Link failed. Generate a fresh code in your NexaMart account or contact support.'
        cid=self.store.identity(sender)
        if cid and (state.get('flow') or {}).get('kind')=='password_wait':
            keep={k:state[k] for k in ('products','catalog','catalog_page','selected_product') if k in state}
            state.clear();state.update(keep);state['cid']=cid
            return '✅ NexaMart account ready! Isi email/password se website par login ho sakta hai. Aap WhatsApp par bhi shopping continue kar sakte hain.'
        if state.get('cid')!=cid:
            # A new signup link must not drop the customer's product selection.
            keep={k:state[k] for k in ('products','catalog','catalog_page','selected_product') if k in state} if not state.get('cid') and cid else {}
            state.clear();state.update(keep);state['cid']=cid;state['language']=language_of(original)

        if l in ('stop','cancel checkout','exit'):
            state.pop('flow',None);return 'Current conversation flow stopped. No pending order was placed by this request.'
        if state.get('flow'):
            if any(p in l for p in ('bank transfer','raast','jazzcash','easypaisa','online payment')):
                return msg('only_cod',state.get('language','roman'))+'\nAapka current flow abhi open hai.'
            if state['flow'].get('kind') in onboarding.KINDS:
                return onboarding.handle(self.store,sender,original,state)
            if not cid:state.pop('flow',None);return self.link_prompt()
            if 'policy' in l or 'delivery charges' in l:
                return self.policy(t)+'\nYour checkout/support flow is still open; reply to the last question to continue.'
            if l=='show cart':return cart_text(self.store.cart(cid))+'\nReply to the previous question to continue.'
            return self.flow(cid,sender,t,state)
        intent,q=route(t,self.config)
        if intent=='signup':
            return 'Ye WhatsApp number pehle se linked hai. MY ORDERS ya SHOW CART likhein.' if cid else onboarding.start(state)
        if intent=='login':
            return 'Aap already logged in hain; SHOW CART ya MY ORDERS likhein.' if cid else onboarding.start(state,'LINK')
        if intent=='cod_only':return msg('only_cod',state.get('language','roman'))
        if intent=='greeting':return GREETING
        if intent=='smalltalk':return SMALLTALK
        if intent=='help':return HELP
        if intent=='catalog':
            raw=self.store.catalog()
            rows=[x for x in (_public_catalog_row(p,self.config.store_url) for p in raw) if x]
            state['catalog']=rows
            return self.catalog_page(state,0)
        if intent in ('catalog_next','catalog_prev','catalog_page'):
            current=state.get('catalog_page',0)
            target=current+1 if intent=='catalog_next' else current-1 if intent=='catalog_prev' else int(q)-1
            return self.catalog_page(state,target)
        if intent=='policy':return self.policy(q)
        if intent=='unknown':
            return ('Main help kar sakta hoon. Aap kya karna chahenge — products dekhna, price/stock poochna, cart ya order check karna, ya customer support? '                     'Misal: “Mujhe headphones dikhao” ya “Mera order kahan hai?”')
        if intent in ('search','stock','details','price'):
            if intent in ('details','stock','price'):
                # Detail, details, info, price, iski detail: use prior selection.
                pronouns={'this','it','that','ye','yeh','iski','iska','iske','is product','this product'}
                if q.casefold().strip() in pronouns:
                    q=''
                if not q:
                    chosen=state.get('selected_product')
                    if chosen:
                        rows=[chosen]
                    elif len(state.get('products',[]))==1:
                        rows=state['products']
                    elif state.get('products'):
                        return 'Kis product ki details chahiye? Number batayein, jaise DETAILS 1. Aapke last results abhi available hain.'
                    else:
                        return 'Zaroor! Kis product ki details chahiye? Product ka naam likhein, ya SHOW PRODUCTS bhejein.'
                elif choose(q,state.get('products',[])):
                    rows=[choose(q,state['products'])]
                else:
                    rows=products_flat(self.store.products(q))
            else:
                if not q:
                    return 'Aap kis product ko search karna chahenge? Misal: “headphones” ya “search charger”.'
                filters={}
                budget=re.fullmatch(r'(.+?)\s+(?:under|below)\s+(\d+)',q,re.I)
                if budget:q=budget[1];filters['max_price']=int(budget[2])
                rows=products_flat(self.store.products(q,**filters))
            # Keep the numbered search/list context when showing one item's details.
            # Otherwise DETAILS 2 after DETAILS 1 would lose product #2.
            if intent=='search' or (intent in ('details','stock') and q and not choose(q,state.get('products',[]))):
                state['products']=rows
            if not rows:
                state.pop('selected_product',None)
                return 'Is naam ka matching NexaMart product nahi mila. Koi doosra naam ya category bata dein.'
            if intent in ('details','stock','price') and len(rows)>1:
                state.pop('selected_product',None)
                return 'Multiple matching products mile hain. Kis ka detail chahiye?\n'+listing(rows,lambda x:x['title']+' — '+money(x['price']))+'\nType DETAILS 1 ya DETAILS 2.'
            if intent=='details':
                p=rows[0];state['selected_product']=p
                # WA_IMAGE_QUEUE: carry image with this exact reply.
                state['_wa_image_path']=str(p.get('image') or '')
                return (p['title']+' — '+money(p['price'])+'\n'+str(p.get('description') or 'No description provided.')[:1800]+'\n'
                    +('In stock' if p['available'] else 'Out of stock')+'\n'
                    +(self.config.store_url+str(p['image']) if str(p.get('image','')).startswith('/') else ''))
            if intent=='price':
                p=rows[0];state['selected_product']=p
                return (p['title']+' ki current displayed price: '+money(p['price'])+'\n'
                        +('In stock.' if p['available'] else 'Out of stock.')
                        +'\nAap DETAILS, ADD 1 ya SHOW CART likh sakte hain.')
            if intent=='stock':
                p=rows[0];state['selected_product']=p
                d=self.store.inventory(p['id'])
                return p['title']+' — '+('available' if d['available_for_sale'] else 'out of stock')+'\nStock quantity: '+str(d['quantity_available'])
            if len(rows)==1:
                state['selected_product']=rows[0]
            else:
                state.pop('selected_product',None)
            return (listing(rows,lambda x:f"{x['title']} — {money(x['price'])} ({'in stock' if x['available'] else 'out of stock'})")
                   +'\nKisi product ki detail ke liye DETAILS 1 likhein, aur cart ke liye ADD 1.')
        if not cid:return self.link_prompt()
        if intent=='cart':return cart_text(self.store.cart(cid))
        if intent=='add':
            qty=1; rows=[]
            if not q or q.casefold() in ('it','this','ye','yeh','iski','iska'):
                selected=state.get('selected_product')
                rows=[selected] if selected else (state.get('products',[]) if len(state.get('products',[]))==1 else [])
                if not rows:
                    return 'Kaunsa product cart mein add karun? Pehle SEARCH ya SHOW PRODUCTS bhejein, phir ADD 1.'
            elif q.isdecimal() and state.get('products'):
                rows=[choose(q,state['products'])] if choose(q,state['products']) else []
            else:
                m=re.fullmatch(r'(\d+)\s+(.+)',q)
                if m:qty=int(m[1]);q=m[2]
                if not 1<=qty<=20:return 'Quantity must be 1–20.'
                rows=products_flat(self.store.products(q)) if q else []
            # The public storefront does not expose selectable variants. Resolve
            # the selected product afresh against the secure commerce API before
            # mutation; never invent a variant or use a stale list price.
            if len(rows)==1 and rows[0] and rows[0].get('catalog_product'):
                listed=rows[0]
                matches=products_flat(self.store.products(listed.get('sku') or listed['title']))
                rows=[x for x in matches if str(x.get('product_id'))==listed['product_id']]
                if not rows:
                    return 'Product changed or is unavailable. Search its exact name and try again.'
            rows=[x for x in rows if x and x['available']]
            if not rows:return 'No matching in-stock product found. Search again.'
            if len(rows)>1:
                state['flow']={'kind':'pick_product','rows':rows,'qty':qty};return 'Select product number:\n'+listing(rows,lambda x:x['title']+' — '+money(x['price']))
            return self.add(cid,rows[0],qty)
        if intent in ('remove','quantity','clear'):
            c=self.store.cart(cid); lines=c['lines']
            if not lines:return 'Cart is empty.'
            if intent=='clear':
                state['flow']={'kind':'confirm_clear','cart_id':c['cart_id'],'expected_line_ids':[x['line_id'] for x in lines]};return cart_text(c)+'\nType CONFIRM CLEAR to empty this cart or STOP.'
            parts=q.split(); line=choose(parts[0],lines) if parts else None
            if not line:return cart_text(c)+'\nUse REMOVE 1 or QUANTITY 1 2 (line number, new quantity).'
            args={'cart_id':c['cart_id'],'line_id':line['line_id']}
            if intent=='quantity':
                if len(parts)!=2 or not parts[1].isdigit() or not 1<=int(parts[1])<=20:return 'Use QUANTITY 1 2 (quantity 1–20).'
                args['quantity']=int(parts[1])
            r=self.store.cart_op(cid,'remove-item' if intent=='remove' else 'update-quantity',**args);return cart_text(r['cart'])
        if intent=='checkout':
            c=self.store.cart(cid)
            if not c['lines']:return 'Cart empty. Search and add products first.'
            addresses=self.store.action(cid,'addresses.list')['addresses']; f={'kind':'address_choice','addresses':addresses};state['flow']=f
            if addresses:return cart_text(c)+'\nSelect saved address number or NEW:\n'+listing(addresses,lambda a:f"{a['recipient_name']} — {a['address_line_1']}, {a['city']}")
            return self.new_address(f)
        if intent=='orders':
            rows=self.store.orders(cid);return listing(rows,order_text) if rows else 'No orders found.'
        if intent in ('status','cancel_order','track'):
            if not q:
                rows=self.store.orders(cid);return (listing(rows,order_text) if rows else 'No orders found.')+'\nType '+{'status':'STATUS','cancel_order':'CANCEL ORDER','track':'TRACK'}[intent]+' followed by order number.'
            o=self.store.resolve(cid,q)
            if intent=='status':return order_text(o)
            if intent=='track':
                try:
                    sh=self.store.action(cid,'shipments.track',order_number=o['order_name'])['shipment'];return order_text(o)+'\nShipment: '+str(sh.get('shipment_number',''))+' | '+str(sh.get('status',''))+' | tracking: '+str(sh.get('tracking_number') or 'Not assigned')
                except StoreError as e:
                    if e.status==404:return order_text(o)+'\nNo shipment found yet.'
                    raise
            if not o['potentially_cancellable']:return 'This order is not cancellable under current store rules.'
            state['flow']={'kind':'confirm_cancel','order_id':o['order_id'],'order_name':o['order_name']};return order_text(o)+'\nType CONFIRM CANCEL to cancel this order or STOP.'
        if intent=='wishlist':
            items=self.store.action(cid,'wishlist.list')['items'];return listing(items,lambda x:str(x.get('product',{}).get('name','Product') if isinstance(x.get('product'),dict) else x.get('product_name','Product'))) if items else 'Wishlist empty.'
        if intent in ('wish_add','wish_remove'):
            rows=self.store.products(q)
            if len(rows)!=1:return 'Please specify one exact product name.'
            r=self.store.action(cid,'wishlist.add' if intent=='wish_add' else 'wishlist.remove',product_reference=rows[0]['id']);return r['message']
        if intent=='tickets':
            items=self.store.action(cid,'tickets.list')['tickets']
            return listing(items,lambda x:f"{x['ticket_number']} — {x['subject']} — {x['status']}") if items else 'No tickets found.'
        if intent=='ticket_status':
            if not q:return 'Ticket number batayein, misal: TICKET STATUS TKT-XXXX.'
            r=self.store.action(cid,'tickets.get',ticket_number=q)
            x=r['ticket'];return f"Ticket {x['ticket_number']} — {x['status']}\n{x['subject']}\nOrder: {x.get('order_number') or 'General'}"
        if intent=='ticket_reply':
            if not q:return 'Ticket number batayein. Example: REPLY TICKET TKT-XXXX'
            state['flow']={'kind':'ticket_reply_message','ticket_number':q}
            return 'Is ticket mein kya naya detail add karna hai? (STOP cancels)'
        if intent=='support':
            rows=self.store.orders(cid)
            state['flow']={'kind':'ticket_order','orders':rows,'issue_hint':t if len(t)>15 else ''}
            return (msg('complaint',state.get('language','roman'))+'\n'
                    +listing(rows,order_text)+'\nOrder ka number choose karein, ya GENERAL likhein.' if rows
                    else 'Aapka koi order nahi mila. GENERAL likhein taake support ticket ban sake.')
        if intent=='returns':
            rows=self.store.action(cid,'returns.list')['returns'];return listing(rows,lambda x:f"{x.get('return_number')} — {x.get('status')}") if rows else 'No return requests.'
        if intent=='return':
            rows=[o for o in self.store.orders(cid) if o['fulfillment_status'].upper()=='DELIVERED'];state['flow']={'kind':'return_order','rows':rows} if rows else None
            return 'Select delivered order:\n'+listing(rows,order_text) if rows else 'No delivered orders available for return.'
        return HELP
    def policy(self,text):
        l=normalize(text).casefold()
        if 'payment' in l or 'bank' in l or 'raast' in l or 'cod' in l:
            return msg('only_cod','roman')
        answer=retrieve(text)
        if not answer.startswith('No approved'):return answer
        if any(k in l for k in ('return','refund','payment','support email','support number')):
            try:
                data=self.store.public_settings()
                if 'return' in l or 'refund' in l:
                    if data.get('return_window_days') is not None:return 'NexaMart currently lists a return window of '+str(data['return_window_days'])+' days. Eligibility and refunds are subject to store review. Type RETURN to request a return.'
                if 'support' in l:return 'NexaMart support: '+str(data.get('support_email') or 'No published email')+' | '+str(data.get('support_phone') or 'No published phone')
            except StoreError:pass
        return answer
    def link_prompt(self):return 'Private shopping ke liye signup ya account linking zaroori hai. Naya customer: SIGNUP. Existing website customer: LOGIN (email OTP). Ya website se one-time LINK code bhejein. Chat mein password mat bhejein.'
    def add(self,cid,p,qty):
        r=self.store.cart_op(cid,'add-item',product_id=p['id'],quantity=qty);return 'Added '+p['title']+'.\n'+cart_text(r['cart'])+'\nType CHECKOUT when ready.'
    def new_address(self,f):f.clear();f.update(kind='address_fields',fields={},index=0);return FIELDS[0][1]
    def shipping(self,cid,f,address):
        data=self.store.action(cid,'shipping.methods',address_id=address['id'])
        f.clear();f.update(kind='shipping',address_id=address['id'],methods=data['methods'],payments=[p for p in data['payment_methods'] if p['value']=='CASH_ON_DELIVERY'])
        if not data['methods']:return 'No shipping method available for this address. Type STOP or contact support.'
        return 'Select delivery method number:\n'+listing(data['methods'],lambda m:m['name']+' — '+money(m['shipping_fee']))
    def quote(self,cid,f):
        # Read cart before quote. Compare quote items; reject a concurrent mismatch.
        if f.get('payment')!='CASH_ON_DELIVERY':
            return msg('only_cod','roman')
        c=self.store.cart(cid);q=self.store.action(cid,'checkout.quote',address_id=f['address_id'],shipping_method_code=f['shipping_code'],payment_method='CASH_ON_DELIVERY')
        if q.get('payment_method')!='CASH_ON_DELIVERY':
            return 'Store COD quote verify nahi kar saka. Order place nahi hua.'
        if not c['lines'] or Decimal(str(c['subtotal_amount']))!=Decimal(str(q['subtotal'])) or [(x['product_title'],x['quantity']) for x in c['lines']]!=[(x['product_title'],x['quantity']) for x in q['items']]:return 'Cart changed. Please type STOP and restart checkout.'
        args={'address_id':q['address_id'],'shipping_method_code':q['shipping_method_code'],'payment_method':q['payment_method'],'cart_id':c['cart_id'],'expected_lines':[{'line_id':x['line_id'],'quantity':x['quantity']} for x in c['lines']],'expected_address':q['address_snapshot'],'expected_total_amount':q['total_amount'],'idempotency_key':str(uuid.uuid4())}
        a=q['address_snapshot']; token=uuid.uuid4().hex[:8].upper()
        summary=('FINAL ORDER SUMMARY\n'+cart_text(c)+'\nDelivery: '+money(q['shipping_fee'])+'\nTotal: '+money(q['total_amount'])+'\nPayment: '+q['payment_method']+'\nRecipient: '+a['recipient_name']+'\nAddress: '+', '.join(str(a.get(k) or '') for k in ('address_line_1','address_line_2','city','province','postal_code','country'))+'\nPhone: '+a['phone_number']+'\nType CONFIRM ORDER '+token+' to place this exact order, or EDIT ADDRESS / STOP.')
        if len(summary)>3900:
            return 'Order summary exceeds WhatsApp message capacity. Use NexaMart website checkout or reduce cart size. Type STOP.'
        f.clear();f.update(kind='confirm_order',args=args,token=token)
        return summary
    def payment_link(self,order_number):
        u=urlsplit(self.config.account_url)
        return f'{u.scheme}://{u.netloc}/payments/{urlquote(str(order_number),safe="")}'
    def flow(self,cid,sender,t,state):
        f=state['flow']; k=f['kind'];l=t.casefold(); done=lambda:state.pop('flow',None)
        if k=='pick_product':
            p=choose(t,f['rows'])
            if not p:return 'Select a valid product number.'
            r=self.add(cid,p,f['qty']);done();return r
        if k=='confirm_clear':
            if l!='confirm clear':return 'Type CONFIRM CLEAR or STOP.'
            r=self.store.cart_op(cid,'clear',cart_id=f['cart_id'],expected_line_ids=f['expected_line_ids']);done();return r['message']
        if k=='confirm_cancel':
            if l!='confirm cancel':return 'Type CONFIRM CANCEL or STOP.'
            r=self.store.cancel(cid,f['order_id']);done();return 'Order '+r['order_name']+' cancelled. Status: '+r['fulfillment_status']
        if k=='address_choice':
            if l=='new':return self.new_address(f)
            a=choose(t,f['addresses'])
            return self.shipping(cid,f,a) if a else 'Choose a saved address number or NEW.'
        if k=='address_fields':
            field,prompt=FIELDS[f['index']]
            if field=='phone_number' and l=='same':t='+'+sender
            if field in ('address_line_2','postal_code') and l=='skip':t=''
            elif not 2<=len(t)<={'recipient_name':150,'city':100,'address_line_1':255,'address_line_2':255,'province':100,'postal_code':20,'country':100,'phone_number':30}[field]:return prompt+' (Please provide a valid value.)'
            if field=='phone_number' and not re.fullmatch(r'\+?[0-9][0-9 -]{6,19}',t):return 'Please provide a valid delivery phone number.'
            f['fields'][field]=t;f['index']+=1
            if f['index']<len(FIELDS):return FIELDS[f['index']][1]
            f['kind']='address_save';return 'Delivery details:\n'+'\n'.join(k.replace('_',' ')+': '+v for k,v in f['fields'].items())+'\nType SAVE ADDRESS to save for checkout or EDIT ADDRESS to start again.'
        if k=='address_save':
            if l=='edit address':return self.new_address(f)
            if l!='save address':return 'Type SAVE ADDRESS or EDIT ADDRESS / STOP.'
            a=self.store.action(cid,'addresses.add',**f['fields'])['address'];return self.shipping(cid,f,a)
        if k=='shipping':
            m=choose(t,f['methods'])
            if not m:return 'Choose a valid delivery method number or STOP.'
            if not m.get('cod_available') or not any(p.get('value')=='CASH_ON_DELIVERY' for p in f['payments']):
                return 'Is delivery method/address ke liye COD available nahi hai. Koi aur delivery method choose karein ya STOP.'
            f['shipping_code']=m['code'];f['payment']='CASH_ON_DELIVERY'
            return self.quote(cid,f)
        if k=='payment':
            # Old persisted checkout states from previous versions must not allow bank payment.
            if l not in ('cod','cash on delivery','1'):
                return msg('only_cod',state.get('language','roman'))
            f['payment']='CASH_ON_DELIVERY';return self.quote(cid,f)
        if k=='confirm_order':
            if l=='edit address':return self.new_address(f)
            if f.get('args',{}).get('payment_method')!='CASH_ON_DELIVERY':
                done();return 'Purana checkout non-COD tha. Order place nahi hoga. CHECKOUT se dobara start karein.'
            if l!=('confirm order '+f['token']).casefold():return 'Order not placed. Type CONFIRM ORDER '+f['token']+' or STOP.'
            try:r=self.store.action(cid,'checkout.place',**f['args'])
            except StoreError as e:
                if e.status in (400,409,422):done();return 'Store rejected this checkout (cart, address, stock or pricing may have changed). Type CHECKOUT to review again.'
                return 'Could not verify the order result. Retry the SAME confirmation code to safely check the same order, or MY ORDERS after STOP.'
            if not r.get('order_number'):return 'Order result uncertain. Retry the same confirmation code.'
            o=r.get('order',{});done();return 'Order placed successfully!\nOrder ID: '+r['order_number']+'\nStatus: '+str(o.get('status','See MY ORDERS'))+'\nPayment status: '+str(o.get('payment_status','See MY ORDERS'))+'\nTotal: '+money(o.get('total_amount',f['args']['expected_total_amount']))
        if k=='ticket_order':
            o=choose(t,f['orders']) or next((x for x in f['orders'] if l==str(x['order_name']).casefold()),None)
            if not o and l not in ('general','none','skip'):
                return 'Valid order number select karein, ya GENERAL likhein. Dusre customer ka order access nahi kar sakte.'
            f['order_id']=o['order_id'] if o else None
            f['order_name']=o['order_name'] if o else 'General'
            hint=f.get('issue_hint','')
            f.update(kind='ticket_message',subject=(hint[:150] if hint else 'Order complaint'))
            return 'Issue detail mein batayein: product/delivery mein kya problem hui? (Password ya card details na bhejein.)'
        if k=='ticket_reply_message':
            if not 3 <= len(t) <= 2000:return '3 se 2000 characters mein details dein.'
            r=self.store.action(cid,'tickets.reply',ticket_number=f['ticket_number'],body=t)
            done();return 'Ticket '+r['ticket']['ticket_number']+' par message save ho gaya. Status: '+r['ticket']['status']
        if k=='ticket_message':
            if not 3<=len(t)<=2000:return 'Please describe the issue in 3–2000 characters.'
            f.update(kind='ticket_confirm',message=t,category=classify((f.get('issue_hint') or '')+' '+t))
            return ('COMPLAINT SUMMARY\nOrder: '+f['order_name']+'\nCategory: '+f['category']+'\nIssue: '+t+
                    '\nType CONFIRM TICKET to save in NexaMart backend, or STOP.')
        if k=='ticket_confirm':
            if l not in ('confirm ticket','haan confirm','yes confirm'):return 'Ticket abhi create nahi hua. CONFIRM TICKET ya STOP likhein.'
            args={'category':f['category'],'priority':'MEDIUM','subject':f['subject'],'message':f['message']}
            if f['order_id'] is not None: args['order_id']=int(str(f['order_id']).split(':')[-1])
            r=self.store.action(cid,'tickets.create',**args)
            done();return '✅ Support ticket Django backend mein save ho gaya: '+r['ticket']['ticket_number']+'. MY TICKETS ya TICKET STATUS <ID> likhein.'
        if k=='return_order':
            o=choose(t,f['rows'])
            if not o:return 'Select a valid order number from the list.'
            f.update(kind='return_item',order=o);return 'Select item number:\n'+listing(o['items'],lambda x:x['product_title']+' × '+str(x['quantity']))
        if k=='return_item':
            item=choose(t,f['order']['items'])
            if not item:return 'Select valid item number.'
            f.update(kind='return_qty',item=item);return 'How many units to return?'
        if k=='return_qty':
            if not t.isdecimal() or not 1<=int(t)<=f['item']['quantity']:return 'Enter a valid quantity.'
            f.update(kind='return_reason',quantity=int(t));return 'Reason: 1 Damaged, 2 Wrong product, 3 Defective, 4 Not as described, 5 Size/fit, 6 Changed mind, 7 Other.'
        if k=='return_reason':
            reason=choose(t,['DAMAGED','WRONG_PRODUCT','DEFECTIVE','NOT_AS_DESCRIBED','SIZE_OR_FIT','CHANGED_MIND','OTHER'])
            if not reason:return 'Choose reason 1–7.'
            f.update(kind='return_details',reason=reason);return 'Any additional details? Type SKIP if none.'
        if k=='return_details':
            f.update(kind='return_confirm',details='' if l=='skip' else t[:1000]);return 'Type CONFIRM RETURN to submit a request (not an automatic refund) or STOP.'
        if k=='return_confirm':
            if l!='confirm return':return 'Type CONFIRM RETURN or STOP.'
            r=self.store.action(cid,'returns.create',order_number=f['order']['order_name'],items=[{'order_item_id':f['item']['line_item_id'],'quantity':f['quantity']}],reason=f['reason'],details=f['details']);done();return 'Return request submitted: '+str(r['return_request']['return_number'])+'. Await store review.'
        done();return HELP
