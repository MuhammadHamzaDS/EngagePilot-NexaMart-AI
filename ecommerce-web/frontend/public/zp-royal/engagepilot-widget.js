(function () {
  "use strict";

  const VERSION = "0.4.1";
  const DEFAULT_ACCENT = "#f2bf6c";
  const DEFAULT_POSITION = "bottom-right";
  const MAX_MESSAGE_LENGTH = 700;
  const DEFAULT_EXCLUDED_PATHS = [
    "/login",
    "/register",
    "/forgot-password",
    "/reset-password",
    "/verify-email",
    "/admin",
  ];

  const QUICK_ACTIONS = [
    { label: "Find products", message: "What products are available?", icon: "search" },
    { label: "Check stock", message: "I want to check product stock.", icon: "box" },
    { label: "My orders", message: "Show me my recent orders.", icon: "bag", requiresCustomer: true },
    { label: "Return policy", message: "What is your return policy?", icon: "shield" },
  ];

  // Trusted, deterministic same-origin navigation. Never use LLM-supplied URLs,
  // arbitrary domains, or message content as a path.
  function requestedStorePage(message) {
    let text = String(message || "").toLowerCase().replace(/[.!?]+$/, "").trim().replace(/\s+/g, " ");
    // Exact page commands only. Leave shopping actions, questions and addresses to the agent.
    const verb = /^(?:please |plz |bhai |mujhe |muje )*(?:open |go to |navigate to |visit |show me |take me to |kholo |dikhao )/;
    const end = / (?:pe |par |pr |ko )?(?:open karo|open krdo|kholo|khol do|dikhao|dikha do|le jao|le chalo|jao|jana hai|open|chalo)$/;
    if (!verb.test(text) && !end.test(text)) return null;
    text = text.replace(verb, "").replace(end, "").replace(/^(?:(?:my|the|mera|mere|meri|mujhe|muje|bhai|please) )+/, "")
      .replace(/ (?:ka )?(?:page|section|screen|safha)$/, "");
    const pages = [
      ["home|homepage|main", "/"], ["wishlist|wish list", "/wishlist"],
      ["returns|return requests", "/returns"], ["support|tickets|support tickets|complaints", "/tickets"],
      ["new ticket|create ticket|ticket form|complaint form", "/tickets/create"],
      ["order history|orders|recent orders", "/orders"], ["checkout", "/checkout"],
      ["cart|basket|shopping cart", "/cart"], ["products|all products|catalog|shop|store", "/products"],
      ["men|mens|men's|men collection|men's collection|mens collection", "/products?gender=MEN"],
      ["women|womens|women's|women collection|women's collection|womens collection", "/products?gender=WOMEN"],
      ["kids|kids collection|children", "/products?gender=KIDS"],
      ["coupon|coupons|offers|discounts", "/coupons"], ["profile|account", "/account"],
      ["shipping|shipments", "/shipments"], ["ai fashion studio|fashion studio", "/fashion-studio"],
      ["virtual try on|virtual try-on|try on|try-on", "/virtual-try-on"],
      ...["size-finder","notifications","recently-viewed","complete-my-look","digital-wardrobe",
         "product-comparison","fabric-intelligence","try-on-history","fashion-profile","color-advisor",
         "reviews","security","email-preferences","store-information"].map(p => [p.replace(/-/g," "), "/"+p])
    ];
    const hit = pages.find(([names]) => names.split("|").includes(text));
    return hit ? {path: hit[1], label: hit[0].split("|")[0]} : null;
  }

  function storeHelp(message) {
    const text = message.toLowerCase();
    if (!/\b(how|kaise|kese|kesy|kaisay|kaisy|tarika|tareeqa)\b/.test(text)) return "";
    if (/\b(coupon|coupons|promo code)\b/.test(text))
      return "Open Coupons se eligible offers dekhein. Checkout mein shipping number ke saath code bhejein (1 CODE), ya total ke baad Coupon CODE likhein. CODE ki jagah apna asli code likhein. Discount aur total check karke hi confirm karein.";
    if (/\b(ticket|complaint|shikayat)\b/.test(text) && /\b(register|create|submit|raise|file|bana|banau|karon|karun|kru|darj)\b/.test(text))
      return "Open New Ticket likhein. Sign in karke relevant order, category, subject aur issue ki details dein. Submit ke baad Open Tickets se status dekhein. Aap yahan chat mein bhi apna issue bata sakte hain.";
    return "";
  }

  // Product questions use fresh public storefront reads. No checkout or cart writes.
  const catalogBase = document.currentScript?.dataset.zpCatalog;
  const clean = x => String(x??'').toLowerCase().replace(/[^a-z0-9]+/g,' ').trim();
  const aliases = {small:'S',s:'S',medium:'M',med:'M',m:'M',large:'L',l:'L',
    'extra small':'XS',xs:'XS','extra large':'XL',xl:'XL',xxl:'XXL','2xl':'XXL',xxxl:'3XL'};
  const sizeKey = x => aliases[clean(x)] || String(x||'').trim().toUpperCase();
  const money = n => 'Rs. '+(n/100).toLocaleString('en-PK',{maximumFractionDigits:2});
  const cost = p => Math.round(100*Number(p.final_price ?? p.discount_price ?? p.price));
  const live = p => p.is_active!==false && p.in_stock===true && Number(p.available_stock??p.stock)>0;
  function shoppingIntent(input) {
    const t=clean(input.replace(/(\d),(?=\d{3})/g,'$1'));
    if (/\b(add|remove|cart|order|checkout|confirm|ticket|coupon|buy|change|return|cancel|wishlist|guide|chart|fit|pehnu|select)\b/.test(t)) return;
    const limit=t.match(/\b(\d{3,7})\b/);
    if (limit && /\b(outfits?|look|libas|dress|jor[ah]|combo)\b/.test(t))
      return {kind:'budget',limit:Number(limit[1])*100,t};
    if (/\b(shoes?|footwear|joot[ae]y?|jut[ae]y?|chappal|loafers?|khussa)\b/.test(t) &&
        /\b(match|matching|sath|saath|pair|suit|compatible)\b/.test(t))
      return {kind:'shoes',t};
    const size=t.replace(/^s (mein|me|main) /,"is $1 ").match(/\b(extra small|extra large|small|medium|med|large|xs|xl|xxl|xxxl|2xl|3xl|s|m|l)\b/);
    const sizeQ=/\bsizes?\b/.test(t);
    if (sizeQ && /\b(kon|konse|konsay|kaun|kaunse|kya|which|what|sizes|available|stock|dikhao|batao|size hai)\b/.test(t)
        || size && /\b(stock|available|hai|milega|milay)\b/.test(t))
      return {kind:'sizes',size:sizeKey(size?.[1] || (sizeQ && t.match(/\b\d{1,2}\b/)?.[0]) || ''),t};
  }
  async function pages(path,signal) {
    const rows=[];
    for (let i=1;i<=12;i++) {
      const u=new URL(catalogBase.replace(/\/+$/,'')+'/'+path,location.origin);
      u.searchParams.set('page',i);u.searchParams.set('page_size','60');
      const r=await fetch(u,{credentials:'omit',cache:'no-store',signal});
      if (!r.ok) throw Error('catalog');
      const data=await r.json();
      const items=Array.isArray(data)?data:(data.results??data.products??data.data);
      if(!Array.isArray(items)) throw Error('catalog format');
      rows.push(...items.filter(x=>x && x.is_active!==false));
      if(!data.next) return rows;
    }
    throw Error('incomplete');
  }
  const variants=(p,signal)=>pages('variants/products/'+encodeURIComponent(p.slug)+'/',signal);
  function identify(products,text) {
    const phrase=' '+clean(text)+' ';
    const exact=products.filter(p=>phrase.includes(' '+clean(p.name)+' '));
    if(exact.length) return exact;
    const words=clean(text).split(' ').filter(w=>w.length>2 && !/^(available|size|sizes|stock|medium|small|large|show|the|with|for|matching|shoes|shoe|mein|hai|hain|sath|saath|iske|konsay|konse|dikhao|mujhe|muje|this|price|iski|what|and|please|under|outfit|suggest|koi|acha|andar|karo)$/.test(w));
    const relevant=words.filter(w=>products.some(p=>clean(p.name).split(' ').includes(w)));
    return relevant.length?products.filter(p=>relevant.every(w=>clean(p.name).split(' ').includes(w))):[];
  }
  function focus(products,history,intent) {
    const previous=history.slice(0,-1).slice(-16).reverse();
    const slug=location.pathname.match(/^\/products\/([^/]+)\/?$/)?.[1];
    const direct=identify(products,intent.t.replace(/\b(shoes?|footwear|matching|sath|saath|chappal|loafers?|khussa)\b/g,intent.kind==='shoes'?' ':'$&'));
    if(direct.length===1) return direct;
    for(const msg of previous) {
      if(msg.role==='assistant' && msg.zpFocus) return direct.length?direct:products.filter(p=>p.slug===msg.zpFocus);
      if(msg.role==='assistant' && msg.zpItems?.length) break;
      if(msg.role==='assistant' && msg.capabilityKey==='products.search') {
        const names=products.filter(p=>(' '+clean(msg.text)+' ').includes(' '+clean(p.name)+' '));
        if(names.length) return names;
      }
      if(msg.role==='user' && !shoppingIntent(msg.text)){
        const matches=identify(products,msg.text);
        if(matches.length) return matches;
      }
    }
    return direct.length?direct:products.filter(p=>p.slug===slug);
  }
  function sizeReply(p,rows,want) {
    const bySize=new Map();
    for(const v of rows) {
      const opts=v.options||[];
      const field=opts.find(o=>/\b(size|sizes)\b/.test(clean(o.attribute_name+' '+o.attribute_slug)));
      const label=field?.display_value||field?.value_name||field?.value_slug;
      const fallback=opts.find(o=>Object.hasOwn(aliases,clean(o.display_value||o.value_name)) && !/color|colour/i.test(o.attribute_name||''));
      const key=sizeKey(label||fallback?.display_value||fallback?.value_name);
      if(!key)continue;
      if(!bySize.has(key))bySize.set(key,[]);
      bySize.get(key).push(v);
    }
    const head=p.name+'\n';
    if(!bySize.size) return head+'Size-wise stock catalog mein listed nahi hai. '+(live(p)?'Product ka overall stock hai, lekin specific size confirm nahi kar sakta.':'Filhaal product stock mein nahi hai.')+(p.size_guide?'\nSize guide: '+p.size_guide.slice(0,220):'');
    const all=[...bySize].map(([k,vs])=>k+(vs.some(live)?'':' (out of stock)'));
    if(!want) return head+'Sizes: '+all.join(', ')+'.';
    const list=bySize.get(want);
    if(!list)return head+want+' listed nahi hai. Sizes: '+all.join(', ');
    const available=list.filter(live);
    const name=want==='M'?'Medium (M)':want;
    if(!available.length)return head+name+' out of stock hai. Sizes: '+all.join(', ');
    return head+name+' stock mein hai.\n'+available.map(v=>{
      const other=(v.options||[]).filter(o=>!/\bsize(s)?\b/.test(clean(o.attribute_name+' '+o.attribute_slug))).map(o=>o.display_value||o.value_name).filter(Boolean);
      return [...other,v.stock+' available',Number.isFinite(cost(v))?money(cost(v)):null].filter(Boolean).join(' · ');
    }).join('\n');
  }
  function group(p) {
    const n=clean(p.name);
    if(/\b(shoes?|khussa|loafers?|heels?|sneakers?|slippers?|chappals?|sandals?|slides|boots?|juttis?|mojari)\b/.test(n)||/footwear/i.test(p.category?.name||''))return 'shoe';
    if(/\b(shalwar kameez|suit|dress|co ord|kurta set|kurta pajama|two piece|three piece|2 piece|3 piece)\b/.test(n))return 'set';
    if(/\b(pants?|trousers?|shalwar|pajama|jeans|palazzo|skirt|leggings)\b/.test(n))return 'bottom';
    if(/\b(kurta|kurti|kameez|shirt|top|blouse|polo|tee|tshirt)\b/.test(n))return 'top';
    return '';
  }
  const gender=p=>p?.gender && p.gender!=='UNISEX'?p.gender:'';
  function compatible(a,b) {return !gender(a)||!gender(b)||gender(a)===gender(b)}
  function rank(base,p) {
    const name=clean(p.name),source=clean(base?.name);
    let score=0;
    if(base?.clothing_type && base.clothing_type!=='OTHER' && base.clothing_type===p.clothing_type)score+=2;
    if(/kurta|kameez|eastern|suit/.test(source) && /peshawari|khussa|chappal|shalwar|pajama/.test(name))score+=5;
    if(/black/.test(source)&&/black|brown|white|beige/.test(name))score+=3;
    if(/\b(black|white|beige|brown|navy)\b/.test(name))score++;
    return score;
  }
  async function advise(widget,intent,signal) {
    const products=(await pages('catalog/products/',signal)).filter(p=>p.name && p.slug);
    const choices=focus(products,widget.messages,intent),base=choices.length===1?choices[0]:null;
    if(!base && intent.kind!=='budget')return {text:'Kis product ke liye? Product ka naam aur apna sawal saath likhein.'+(choices.length?'\n'+choices.slice(0,5).map(p=>p.name).join('\n'):'')};
    if(intent.kind==='sizes') return {text:sizeReply(base,await variants(base,signal),intent.size),zpFocus:base.slug};
    const target=/\b(women|womens|ladies)\b/.test(intent.t)?'WOMEN':/\b(men|mens)\b/.test(intent.t)?'MEN':/\bkids\b/.test(intent.t)?'KIDS':gender(base);
    const options=products.filter(p=>live(p)&&compatible({gender:target},p)&&
      (intent.kind==='shoes'?group(p)==='shoe':['set','top','bottom'].includes(group(p))));
    const priced=[];
    for(let i=0;i<options.length;i+=4){
      await Promise.all(options.slice(i,i+4).map(async p=>{
        if(!p.has_variants){if(cost(p)>0)priced.push(p);return}
        const stocks=(await variants(p,signal)).filter(v=>live(v)&&cost(v)>0).sort((a,b)=>cost(a)-cost(b));
        if(stocks.length)priced.push({...p,final_price:stocks[0].final_price,from:true});
      }));
    }
    priced.sort((a,b)=>rank(base,b)-rank(base,a)||cost(a)-cost(b)||a.name.localeCompare(b.name));
    const detail=p=>p.name+' · '+(p.from?'from ':'')+money(cost(p));
    if(intent.kind==='shoes'){
      const shoes=priced.slice(0,3);
      return {text:base.name+' ke saath '+(shoes.length?'ye footwear try karein:\n'+shoes.map(detail).join('\n'):'abhi compatible footwear stock mein nahi mila.'),zpFocus:base.slug,zpItems:shoes};
    }
    const looks=priced.filter(p=>group(p)==='set').map(p=>[p]);
    for(const top of priced.filter(p=>group(p)==='top')){
      for(const bottom of priced.filter(p=>group(p)==='bottom'&&compatible(top,p)))looks.push([top,bottom]);
    }
    const total=look=>look.reduce((n,p)=>n+cost(p),0);
    const score=look=>look.some(p=>p.slug===base?.slug)?100:look.length===1?6:rank(look[0],look[1]);
    const best=looks.filter(l=>total(l)<=intent.limit).sort((a,b)=>score(b)-score(a)||total(a)-total(b))[0];
    const stockNote='\nDelivery alag hai. Size select karne par price badal sakti hai.';
    if(best)return {text:best.map(detail).join('\n')+'\n'+(best.some(p=>p.from)?'Starting total: ':'Total: ')+money(total(best))+stockNote,zpItems:best};
    const singles=priced.filter(p=>cost(p)<=intent.limit).sort((a,b)=>cost(a)-cost(b)).slice(0,3);
    return {text:money(intent.limit)+' mein complete outfit verify nahi hua.'+(singles.length?' Ye individual pieces budget mein hain:\n'+singles.map(detail).join('\n')+stockNote:'')+(looks.length?'\nSab se kam outfit total: '+money(Math.min(...looks.map(total)))+'.':''),zpItems:singles};
  }

  // Private module reference provided by the storefront loader. These are the
  // same signed-in customer services used by the cart and wishlist pages.
  const storeActions = document.currentScript?.zpServices;
  function cartRequest(input) {
    const t=String(input).toLowerCase().trim().replace(/[.!]+$/,'').replace(/\s+/g,' ')
      .replace(/^please /,'').replace(/ please$/,'');
    if(/^(?:(?:mere|meray|mera|meri|my) )?(?:cart|basket) (?:mein|main|me|mai) (?:kya|kia)(?: (?:kya|kia))? (?:hai|ha|hain|hy)\??$/.test(t)
      || /^(?:what is|what's) in my cart\??$/.test(t) || /^(?:show|list) (?:my )?cart (?:items|contents)$/.test(t))return {kind:'list'};
    const update=t.match(/^(?:(?:iski|is ki|is ke|uski|its|set|change|cart|set the|change the) )?(?:qty|quantity) (?:to |wapis |wapas |back to )?(\d{1,3})(?: (?:kar do|kardo|kro|karo|krdo|kr do|set karo))?$/);
    if(update)return {kind:'update',quantity:Number(update[1])};
    const subject='(?:(?:iska|is ka|is ki|iski|ye|yeh|ise|isay|isko|is ko|this|it|this item|this product|is kurte ko|is kurtay ko|is kurta ko|is product ko) )?';
    const size='(extra small|extra large|small|medium|large|med|xs|s|m|l|xl|xxl|2xl|3xl)';
    const ending=' (?:mein|main|mai|me|ma|may|m) (?:bhi |b )?(?:add|daal|dal)';
    const finish='(?: (?:kar do|kardo|kro|karo|krdo|kr do|do))?';
    const add=t.match(new RegExp('^'+subject+'(?:size )?'+size+'(?: size)? cart'+ending+finish+'$')) ||
      t.match(new RegExp('^add (?:it |this )?(?:in )?(?:size )?'+size+'(?: size)? to (?:my )?cart$'));
    if(add)return {kind:'add',size:sizeKey(add[1])};
    if(new RegExp('^'+subject+'wish ?list (?:mein|main|mai|me|ma|may|m) (?:bhi |b )?(?:save|add)'+finish+'$').test(t)
        || /^(?:add|save) (?:it|this|this product) (?:to|in) (?:my )?wish ?list$/.test(t))
      return {kind:'wish',kurta:/kurt/.test(t)};
  }
  function cartSummary(cart) {
    if(!cart.items.length)return 'Aapka cart abhi khaali hai.';
    return cart.items.map((line,i)=> (i+1)+'. '+(line.variant?.variant_name||line.display_name||line.product.name)
      +' × '+line.quantity+' — '+money(Math.round(Number(line.line_total)*100))).join('\n')
      +'\nSubtotal: '+money(Math.round(cart.subtotal*100))+' (delivery alag)';
  }
  async function runStoreRequest(widget,request) {
    const api=storeActions;
    const userKey=()=>String(api.user()?.id??api.user()?.email??'');
    const actor=userKey();
    const check=()=>{if(!api.token() || !actor || actor!==userKey())throw Error('login')};
    check();
    const fetchCart=async()=>{check();const data=await api.fetchCart();check();return data};
    const emit=()=>window.dispatchEvent(new CustomEvent('engagepilot:cart-changed',{detail:{resource:'cart'}}));
    if(request.kind==='list') {
      const cart=await fetchCart();
      emit();return {text:cartSummary(cart)};
    }
    const prior=widget.messages.slice(0,-1).reverse().find(m=>m.zpLine || m.zpFocus || m.zpItems?.length || m.capabilityKey==='products.search');
    const lineId=prior?.zpAccount===actor?prior.zpLine:null;
    const ambiguous={text:'Exact product clear nahi hai. Pehle ek product uske naam se search karein, phir size ya quantity batayein.'};
    if(prior?.zpAccount && prior.zpAccount!==actor)return ambiguous;
    if(request.kind==='update'){
      if(request.quantity<1)return {text:'Quantity 1 ya us se zyada rakhein. Cart change nahi hua.'};
      const cart=await fetchCart();
      const line=lineId?cart.items.find(i=>i.id===lineId):
        cart.items.length===1 && (!prior || prior.zpFocus===cart.items[0].product.slug)?cart.items[0]:null;
      if(!line)return {text:cart.items.length?'Kis item ki quantity badalni hai? Product aur size ke saath request bhejein.':'Cart khaali hai. Pehle product add karein.'};
      const wanted=request.quantity,stock=Number(line.variant?.stock??line.product.stock);
      if(wanted>stock)return {text:'Is item ke sirf '+stock+' available hain. Quantity change nahi hui.'};
      if(line.quantity!==wanted){
        check();await api.updateCartItem({itemId:line.id,quantity:wanted}); emit();
      }
      const after=await fetchCart();
      if(!after.items.some(i=>i.id===line.id && i.quantity===wanted))throw Error('verify');
      return {text:'Quantity '+wanted+' hai.\n'+cartSummary(after),zpLine:line.id,zpFocus:line.product.slug,zpAccount:actor};
    }
    const controller=new AbortController();
    const timer=setTimeout(()=>controller.abort(),10000);
    let product,variant;
    try{
      const products=await pages('catalog/products/',controller.signal);
      const candidates=focus(products,widget.messages,{kind:'context',t:''});
      if(candidates.length!==1)return ambiguous;
      product=candidates[0];
      if(!product.id || !product.slug || request.kurta && !/\bkurta\b/i.test(product.name))return ambiguous;
      if(request.kind==='add'){
        const rows=await variants(product,controller.signal);
        const choices=rows.filter(v=>v.options?.some(o=>
          /\bsizes?\b/.test(clean(o.attribute_name+' '+o.attribute_slug)) &&
          [o.display_value,o.value_name,o.value_slug].some(value=>sizeKey(value)===request.size)));
        if(choices.length>1)return {text:'Is size mein multiple options hain. Product page par exact colour select karein.',zpItems:[product]};
        if(choices.length!==1 || !choices[0].id || !live(choices[0]))
          return {text:'Cart change nahi hua. '+sizeReply(product,rows,request.size),zpFocus:product.slug};
        variant=choices[0];
      }
    }finally{clearTimeout(timer)}
    check();
    if(request.kind==='wish'){
      const saved=await api.addWishlistItem(product.id);
      window.dispatchEvent(new Event('zarposh:wishlist-changed'));
      check();
      if(saved?.wishlist_item?.product?.id!==product.id)throw Error('verify');
      return {text:product.name+' aapki wishlist mein hai.',zpFocus:product.slug,zpLine:lineId,zpAccount:actor};
    }
    const before=await fetchCart();
    const same=i=>i.product.id===product.id && i.variant?.id===variant.id;
    const count=before.items.find(same)?.quantity||0;
    if(count>=variant.stock)return {text:'Available stock pehle se cart mein hai. Quantity change nahi hui.'};
    check();
    const saved=await api.addCartItem({productId:product.id,variantId:variant.id,quantity:1});
    emit();
    const after=await fetchCart();
    const line=after.items.find(same);
    if(!line || line.id!==saved?.cart_item?.id || line.quantity!==count+1)throw Error('verify');
    return {text:'Cart mein add ho gaya.\n'+cartSummary(after),zpLine:line.id,zpFocus:product.slug,zpAccount:actor};
  }

  // Customer support uses the storefront customer APIs. No AI-generated actions.
  function supportIntent(widget, input) {
    const t=input.trim().toLowerCase().replace(/[?.!]+$/,'').replace(/\s+/g,' ');
    if (/^(?:cancel ticket|cancel complaint|ticket cancel|cancel draft|rehne do)$/.test(t)) return "stop";
    if (t==="confirm ticket") return "submit";
    if (widget.zpDraft) return "continue";
    if (requestedStorePage(input) || storeHelp(input)) return "";
    if (/\b(cancel|checkout|add to cart|buy|place order|order place|change address|delete|refund karo|close ticket)\b/.test(t))return "";
    if (/\b(ticket|tickets|complaint|shikayat)\b/.test(t) && /\b(status|check|track|kahan|update|list|dikhao)\b/.test(t) || /^tkt-[a-z0-9]+$/.test(t)) return "tickets";
    if (/\b(ticket|complaint|shikayat)\b/.test(t) && /\b(register|karo|krni|karni|karna|banao|raise|create|submit|darj|file|chahiye|kru|new|lagani)\b/.test(t)
        || /\b(damaged|broken|toota|phata|wrong product|wrong item|galat product|ghalat product)\b/.test(t) && /\b(mila|aya|aaya|hai|received|got|arrived)\b/.test(t))return "new";
    if (/\b(order|orders|delivery|parcel|shipment|package|ord-[a-z0-9]+)\b/.test(t) &&
        /\b(track|tracking|kahan|kaha|kidhar|status|latest|last|where|kab|update|pohancha|pohncha|recent|list|dikhao)\b/.test(t)
        || /^ord-[a-z0-9]+$/.test(t))return "tracking";
    return "";
  }
  function ticketType(message) {
    const rules=[
      [/damag|broken|toot|phat|torn|defect/i,'DAMAGED_PRODUCT','Damaged product'],
      [/refund|exchange|return/i,'RETURN_REFUND','Return or refund'],
      [/payment|charge|paid|paisy/i,'PAYMENT_ISSUE','Payment issue'],
      [/late|delay|parcel|deliver|nahi mila|nhi mila/i,'DELIVERY_ISSUE','Delivery issue']
    ];
    return rules.find(r=>r[0].test(message)) || [null,'ORDER_ISSUE','Order issue'];
  }
  async function supportAnswer(widget,kind,input) {
    const api=storeActions;
    const text=input.trim(), cmd=text.toLowerCase();
    const orderRef=text.match(/\bORD-[a-z0-9]+\b/i)?.[0].toUpperCase();
    const ticketRef=text.match(/\bTKT-[a-z0-9]+\b/i)?.[0].toUpperCase();
    const actor=()=>api?.token() && String(api.user()?.id??api.user()?.email??'');
    const owner=actor(), draft=widget.zpDraft;
    const end=()=>{widget.zpDraft=null};
    const check=()=>{if(!owner||actor()!==owner)throw Error('login')};
    const read=async promise=>{const value=await promise;check();return value};
    const summary=o=>o.order_number+' · '+o.status+' · '+money(Math.round(Number(o.total_amount)*100));
    const ticketLine=t=>[t.ticket_number,t.status,t.order_number,t.subject?.split(' · ORD-')[0]].filter(Boolean).join(' · ');
    if(kind==='stop'){end();return draft?'Draft cancel ho gaya. Koi ticket submit nahi hua.':'Koi active draft nahi hai. Saved tickets unchanged hain.'}
    if(!owner || draft && draft.owner!==owner){end();return 'Customer account mein sign in karke request dobara bhejein.'}
    if(draft && Date.now()>draft.until){end();return 'Draft expire ho gaya. Nayi complaint start karein.'}
    if(kind==='tickets'){
      if(ticketRef) return ticketLine(await read(api.fetchTicket(ticketRef)));
      if(/\btkt[- ]|\d/i.test(text))return 'Poora ticket ID likhein, jaise TKT-…';
      const list=await read(api.fetchTickets());
      return list.length?'Recent tickets\n'+list.slice(0,5).map(ticketLine).join('\n')+'\nFull history ke liye Open Tickets likhein.':'Is account par koi ticket nahi mila.';
    }
    if(kind==='tracking'){
      if(!orderRef && /\bord[- ]|\d/i.test(text))return 'Tracking ke liye poora ORD- wala order number bhejein.';
      if((text.match(/\bORD-/gi)||[]).length>1)return 'Ek waqt mein ek order number bhejein.';
      const orders=orderRef?[await read(api.fetchOrder(orderRef))]:await read(api.fetchOrders({ordering:'-created_at'}));
      if(!orders.length)return 'Is account par abhi koi order nahi mila.';
      if(!orderRef && /\b(orders|list)\b/i.test(text))return orders.slice(0,5).map(summary).join('\n');
      const order=orders[0];
      const lines=[(orderRef?'Order ':'Latest order ')+summary(order)];
      try {
        const sh=await read(api.fetchShipmentForOrder(order.order_number));
        if(sh && sh.order_number===order.order_number){
          lines.push('Shipment: '+sh.status);
          if(sh.courier_name)lines.push('Courier: '+sh.courier_name);
          if(sh.tracking_number)lines.push('Tracking: '+sh.tracking_number);
          if(sh.estimated_delivery_date && !/CANCELLED|DELIVERED|RETURNED/.test(sh.status))lines.push('Estimated delivery: '+sh.estimated_delivery_date);
        }else lines.push('Shipment tracking abhi list mein nahi mili.');
      }catch(e){check();lines.push('Shipment details abhi load nahi ho sakeen.')}
      return lines.join('\n');
    }
    if(kind==='new'){
      if(!orderRef && /\bord[- ]|\b(?:order|id)\s*#?\d/i.test(text))return 'Complaint ke liye sahi ORD- wala order number likhein.';
      const choices=orderRef?[await read(api.fetchOrder(orderRef))]:(await read(api.fetchOrders({ordering:'-created_at'}))).slice(0,5);
      if(!choices.length)return 'Order nahi mila. General help ke liye Open New Ticket likhein.';
      const state={owner,until:Date.now()+600000,step:'order',choices:choices.map(o=>({id:o.id,order_number:o.order_number}))};
      widget.zpDraft=state;
      if(!orderRef) return 'Kis order ki complaint hai?\n'+choices.map((o,i)=>(i+1)+'. '+summary(o)).join('\n')+'\nNumber ya poora ORD- ID bhejein. Rokne ke liye Cancel Ticket likhein.';
      state.order=state.choices[0];state.step='details';
      return orderRef+' ke liye issue ki details likhein. Password, OTP ya card number share na karein. Cancel Ticket se ruk sakte hain.';
    }
    if(!draft)return 'Koi ticket confirmation pending nahi hai. Status ke liye Mere tickets ka status likhein.';
    if(kind==='submit' && draft.step!=='review')return 'Abhi details complete nahi hain. Pehle order aur issue select karein.';
    if(draft.step==='order'){
      const pick=/^[1-5]$/.test(cmd)?draft.choices[Number(cmd)-1]:
        /^(latest|last|latest order|last order)$/.test(cmd)?draft.choices[0]:
        /^ord-[a-z0-9]+$/i.test(cmd)?await read(api.fetchOrder(orderRef)):null;
      if(!pick?.id)return 'List ka number ya ORD- ID bhejein. Rokne ke liye Cancel Ticket likhein.';
      draft.order={id:pick.id,order_number:pick.order_number};draft.step='details';
      return pick.order_number+' ke liye issue detail mein likhein. Password, OTP ya card number share na karein. Rokne ke liye Cancel Ticket likhein.';
    }
    if(draft.step==='details'){
      if (requestedStorePage(input) || /^(cancel|stop|no|nahi|checkout|checkout karo|open cart)$/i.test(text))
        return 'Pehle Cancel Ticket likhein ya complaint ki details dein.';
      if(text.length<8 || /\b(otp|password|cvv|pin)\b|(?:\d[ -]?){13,19}/i.test(text))return 'Sirf issue ki details likhein, kam az kam 8 characters. Sensitive information hata dein.';
      const [,category,subject]=ticketType(text);
      draft.payload={category,subject:subject+' · '+draft.order.order_number,priority:'MEDIUM',orderId:draft.order.id,message:text};
      draft.step='review';
      return 'Review complaint\n'+draft.payload.subject+'\n'+text+'\nSubmit ke liye Confirm Ticket likhein. Edit ke liye Edit Ticket ya rokne ke liye Cancel Ticket.';
    }
    if(cmd==='edit ticket'){draft.step='details';delete draft.payload;return 'Updated issue details likhein.'}
    if(kind!=='submit'||draft.step!=='review')return 'Submit ke liye Confirm Ticket, badalne ke liye Edit Ticket ya rokne ke liye Cancel Ticket likhein.';
    const fresh=await read(api.fetchOrder(draft.order.order_number));
    if(fresh.id!==draft.order.id || fresh.order_number!==draft.order.order_number){end();return 'Order verify nahi hua. Ticket submit nahi hua.'}
    end();
    const result=await read(api.createTicket(draft.payload));
    if(!result.ticket?.ticket_number)throw Error('unverified');
    return 'Complaint registered\n'+ticketLine(result.ticket)+'\nUpdates ke liye Open Tickets likhein.';
  }

  function evidencePicker(widget) {
    const draft=widget.zpDraft;
    if(!draft || draft.step!=='review')return;
    const box=document.createElement('label');
    box.style.cssText='display:grid;gap:8px;margin:8px 0;padding:12px;background:#fff7e7;border:1px solid #c69658;border-radius:12px;color:#48111e;font:14px/1.4 Georgia,serif';
    const field=document.createElement('input');
    field.type='file';field.accept='image/jpeg,image/png,image/webp';
    field.style.cssText='width:100%;min-width:0;max-width:230px;color:#48111e;accent-color:#48111e';
    const state=document.createElement('span');
    state.setAttribute('role','status');
    state.textContent='Optional photo · JPG, PNG or WebP · max 5 MB';
    const remove=document.createElement('button');
    remove.textContent='Remove photo';remove.type='button';remove.hidden=true;
    remove.style.cssText='color:#fff7e7;background:#48111e;border:0;border-radius:16px;padding:6px 10px';
    function reset(){
      field.value='';remove.hidden=true;
      state.textContent='No photo selected.';
      if(widget.zpDraft===draft && draft.payload)draft.payload.attachments=[];
    }
    remove.onclick=e=>{e.preventDefault();reset()};
    field.onchange=()=>{
      const file=field.files[0];
      reset();
      if(!file || widget.zpDraft!==draft || draft.step!=='review')return;
      if(!/\.(jpe?g|png|webp)$/i.test(file.name)||!/^image\/(jpeg|png|webp)$/.test(file.type)||file.size>5242880||!file.size){
        state.textContent='Photo not attached. Choose JPG, PNG or WebP up to 5 MB.';return;
      }
      draft.payload.attachments=[file];remove.hidden=false;
      state.textContent=file.name+' · Upload sirf Confirm Ticket par hoga.';
    };
    box.append(state,field,remove);
    widget.thread.appendChild(box);
    widget.zpPicker=box;
    widget.scrollToBottom();
  }
  function serviceIntent(widget,input) {
    const t=input.toLowerCase().trim().replace(/[.!?]+$/,'').replace(/\s+/g,' ');
    if(widget.zpDraft)return '';
    if(widget.zpAfter){
      const status=/^ret-[a-z0-9]+$/.test(t) ||
        (/\b(ret-[a-z0-9]+|returns?)\b/.test(t) && /\b(status|check|track|tracking|list|dikhao)\b/.test(t));
      if(status && !/\b(confirm|withdraw|cancel|ticket|complaint|policy)\b/.test(t))return 'status';
      return 'continue';
    }
    if(/^confirm (cancel|return|exchange|withdraw)\b/.test(t))return 'expired';
    if(requestedStorePage(input) || /\b(policy|policies|rules|how|kaise|kese|mat|don't|dont|not|nahi|nahin|fees|possible)\b/.test(t))return '';
    if(/\b(ticket|complaint|shikayat)\b/.test(t))return '';
    if(/\b(exchange|replacement)\b/.test(t) && /\b(status|track)\b/.test(t))return 'exchangeStatus';
    if(/\b(ret-[a-z0-9]+|returns?)\b/.test(t)){
      if(/\b(cancel|withdraw)\b/.test(t))return 'withdraw';
      if(/\b(status|check|list|track|dikhao|returns)\b/.test(t)||/^ret-[a-z0-9]+$/.test(t))return 'status';
      return 'return';
    }
    if(/\b(exchange|replacement)\b/.test(t))return 'exchange';
    if(/\bcancel\b/.test(t)&&/\b(order|ord-[a-z0-9]+)\b/.test(t))return 'cancel';
    return '';
  }
  const afterReasons=[
    ['DAMAGED','Damaged'],['WRONG_PRODUCT','Wrong product'],['DEFECTIVE','Defective'],
    ['NOT_AS_DESCRIBED','Not as described'],['SIZE_OR_FIT','Size or fit'],
    ['CHANGED_MIND','Changed mind'],['OTHER','Other']
  ];
  function orderStamp(o) {
    return JSON.stringify([o.id,o.order_number,o.status,o.total_amount,o.payment_status,
      o.items.map(i=>[i.id,i.product,i.variant,i.quantity,i.unit_price]).sort((a,b)=>a[0]-b[0])]);
  }
  async function serviceTurn(w,kind,input){
    const api=storeActions;
    const raw=input.trim(),t=raw.toLowerCase().replace(/\s+/g,' ');
    const owner=()=>api?.token() && String(api.user()?.id??api.user()?.email??'');
    const who=owner();
    const stop=msg=>{w.zpAfter=null;return msg};
    const guard=()=>{if(!who||owner()!==who)throw Error('login')};
    const read=async p=>{const data=await p;guard();return data};
    const ref=raw.match(/\bORD-[a-z0-9]+\b/i)?.[0].toUpperCase();
    const ret=raw.match(/\bRET-[a-z0-9]+\b/i)?.[0].toUpperCase();
    const orderLine=o=>o.order_number+' · '+o.status+' · '+money(Math.round(o.total_amount*100));
    const returnLine=r=>r.return_number+' · '+r.order_number+' · '+r.status;
    const name=i=>i.variant_name||i.product_name;
    const itemLine=i=>name(i)+' × '+i.quantity;
    const choice=(list)=>/^[1-9]\d?$/.test(t)?list[Number(t)-1]:null;
    const numbered=(list,fn)=>list.map((x,i)=>(i+1)+'. '+fn(x)).join('\n');
    const exit='\nBina submit kiye rukne ke liye Stop likhein.';
    let d=w.zpAfter;
    if(!who || d && d.who!==who)return stop('Customer account mein sign in karke dobara start karein.');
    if(kind==='expired'||d && kind!=='status' && d.until<Date.now())return stop('Koi active confirmation nahi hai. Status check karein.');
    if(d && /^(stop|cancel|no|nahi|rehne do|cancel draft|abort)$/.test(t))return stop('Draft band ho gaya. Koi change nahi hua.');
    if(d && /^(cancel ticket|cancel checkout|cancel order|cancel return|cancel exchange|cancel request|stop request)$/.test(t))return stop('Draft band ho gaya. Koi change nahi hua.');
    if(kind==='exchangeStatus')return 'Exchange ki progress ke liye Open Tickets likhein ya apna TKT- wala number bhejein.';
    if(kind==='status'){
      const note=d?stop('Pichla draft band hua. Koi request submit nahi hui.\n'):'';
      if(ret)return note+returnLine(await read(api.fetchReturnRequest(ret)));
      const list=(await read(api.fetchReturns())).filter(r=>!ref||r.order_number===ref);
      return note+(list.length?numbered(list.slice(0,6),returnLine):'Recent list mein koi return nahi mila. Exact RET- ID se check kar sakte hain.');
    }
    function review(number,description){
      d.step='review';
      d.confirm='Confirm '+d.kind[0].toUpperCase()+d.kind.slice(1)+' '+number;
      return description+'\nApprove karne ke liye poora message bhejein:\n'+d.confirm+exit;
    }
    if(!d){
      if((raw.match(/\b(?:RET|ORD)-/ig)||[]).length>1)return 'Ek waqt mein ek ID bhejein.';
      d=w.zpAfter={who,kind,until:Date.now()+600000,step:'select'};
      if(kind==='withdraw'){
        if(!ret)return stop('Return withdraw karne ke liye Cancel Return ke saath exact RET- ID likhein. Return status se ID milegi.');
        const r=await read(api.fetchReturnRequest(ret));
        if(!r.can_customer_cancel)return stop(returnLine(r)+' · Is stage par withdrawal available nahi hai.');
        d.ret=ret;
        return review(ret,'Withdraw return request?\n'+returnLine(r)+'\nOriginal order cancel nahi hoga.');
      }
      if(!ref){
        const all=await read(api.fetchOrders({ordering:'-created_at'}));
        const eligible=all.filter(o=>kind==='cancel'?o.can_cancel===true:o.status==='DELIVERED');
        d.selection=eligible.slice(0,6).map(o=>o.order_number);
        if(!d.selection.length){
          const hint=kind==='cancel'?'Sirf pending ya confirmed orders cancel ho sakte hain.':'Sirf delivered orders ke liye '+kind+' request kar sakte hain.';
          return stop('Recent list mein eligible order nahi mila. '+hint+'\nPurane order ke liye "'+kind+' ORD-…" likhein aur ORD-… ki jagah poora order number dein.');
        }
        return (kind==='cancel'?'Cancel karne ke liye pending ya confirmed order chunein.':'Sirf delivered orders ke liye '+kind+' request kar sakte hain.')+
          '\n'+numbered(eligible.slice(0,6),orderLine)+'\nList number ya exact ORD- ID bhejein.'+exit;
      }
    }
    if(d.step==='select'){
      const id=kind!=='continue'?ref:/^ord-[a-z0-9]+$/i.test(t)?ref:choice(d.selection||[]);
      if(!id)return 'List number ya poora ORD- number bhejein.'+exit;
      const o=await read(api.fetchOrder(id));
      if(o.order_number!==id || !Array.isArray(o.items))return stop('Order verify nahi hua.');
      d.id=id;d.stamp=orderStamp(o);
      if(d.kind==='cancel'){
        if(!o.can_cancel)return stop(orderLine(o)+'\nAb ye order cancel nahi ho sakta.');
        return review(id,'Poora order cancel karna hai?\n'+orderLine(o)+'\n'+o.items.map(itemLine).join('\n')+'\nCancellation undo nahi ho sakti.');
      }
      if(o.status!=='DELIVERED')return stop(orderLine(o)+'\nSirf delivered order select karein.');
      if(d.kind==='return' && !o.delivered_at)return stop('Delivery date record mein nahi hai. Support se date verify karwayein.');
      if(!o.items.length)return stop('Order mein koi item nahi mila.');
      d.items=o.items;d.step='item';
      return orderLine(o)+'\n'+numbered(o.items,itemLine)+'\nEk item ka list number bhejein.'+exit;
    }
    if(d.step==='item'){
      d.line=choice(d.items);
      if(!d.line)return 'Valid item number bhejein.'+exit;
      d.step='quantity';
      return name(d.line)+' · Quantity kitni hai? 1 se '+d.line.quantity+' tak number likhein.'+exit;
    }
    if(d.step==='quantity'){
      if(!/^[1-9]\d*$/.test(t)||Number(t)>d.line.quantity)return 'Valid quantity 1 se '+d.line.quantity+' tak honi chahiye.'+exit;
      d.qty=Number(t);
      if(d.kind==='exchange'){
        d.step='size';
        return 'Kaunsa naya size chahiye? Misal ke taur par Large ya 42. Support team stock aur approval check karegi.'+exit;
      }
      d.step='reason';
      return 'Return reason ka number select karein:\n'+numbered(afterReasons,r=>r[1])+exit;
    }
    const line=d.line?name(d.line)+' × '+d.qty:'';
    if(d.step==='size'){
      if(!/^(?:xxs|xs|s|small|m|medium|l|large|xl|xxl|xxxl|[2-6]xl|extra large|extra small|[1-9]\d?(?:\.5)?)$/.test(t))return 'Sirf required size bhejein, jaise XL.'+exit;
      d.size=raw;
      return review(d.id,'Size exchange support ticket\n'+line+' → '+raw+'\nReplacement abhi approve ya reserve nahi hui.');
    }
    if(d.step==='reason'){
      d.reason=choice(afterReasons);
      if(!d.reason)return 'Reason ka number 1 se 7 tak bhejein.'+exit;
      d.step='detail';
      return 'Short details dein ya Skip likhein. Password aur payment details share na karein.'+exit;
    }
    if(d.step==='detail'){
      if(/\b(otp|password|cvv|pin)\b|(?:\d[ -]?){13,19}/i.test(raw))return 'Sensitive data hata kar details dobara bhejein.'+exit;
      d.details=t==='skip'?'':raw;
      return review(d.id,'Return request\n'+line+' · '+d.reason[1]+'\n'+d.details+'\nRefund store review ke baad decide hoga.');
    }
    if(d.step!=='review'||!d.confirm||t!==d.confirm.toLowerCase())return 'Confirm karne ke liye exact message bhejein:\n'+d.confirm+exit;
    w.zpAfter=null;
    if(d.kind==='withdraw'){
      const r=await read(api.fetchReturnRequest(d.ret));
      if(!r.can_customer_cancel||r.return_number!==d.ret)return 'Return status badal gaya. Pehle status check karein.';
      const result=await read(api.cancelReturnRequest(d.ret));
      if(result.returnRequest?.status!=='CANCELLED'||result.returnRequest.return_number!==d.ret)throw Error('verify');
      return returnLine(result.returnRequest);
    }
    const current=await read(api.fetchOrder(d.id));
    if(orderStamp(current)!==d.stamp)return 'Order change ho gaya. Koi action nahi kiya. Dobara review karein.';
    if(d.kind==='cancel' && current.can_cancel===true){
      const result=await read(api.cancelOrder(d.id));
      if(result.order?.status!=='CANCELLED'||result.order.order_number!==d.id)throw Error('verify');
      return orderLine(result.order)+'\nOrder cancel ho gaya. Open My Orders se verify karein.';
    }
    if(current.status!=='DELIVERED'||!d.line)return 'Eligible order nahi mila.';
    if(d.kind==='exchange'){
      const result=await read(api.createTicket({orderId:current.id,productId:d.line.product,category:'RETURN_REFUND',
        priority:'MEDIUM',subject:'Size exchange · '+d.id,message:'Size exchange request for '+line+' (order item '+d.line.id+'). Requested size: '+d.size}));
      if(!result.ticket?.ticket_number||result.ticket.order_number!==d.id)throw Error('verify');
      return 'Size exchange request: '+result.ticket.ticket_number+' · '+result.ticket.status+'\nSupport approval pending hai. Replacement reserve nahi hui.';
    }
    if(d.kind!=='return')throw Error('invalid');
    const result=await read(api.createReturnRequest({orderId:current.id,reason:d.reason[0],details:d.details,items:[{order_item_id:d.line.id,quantity:d.qty}]}));
    if(!result.returnRequest?.return_number||result.returnRequest.order_number!==d.id)throw Error('verify');
    return 'Return request registered\n'+returnLine(result.returnRequest)+'\nRefund abhi issue nahi hua.';
  }

  const ICONS = {
    spark: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 2.5l1.4 4.2a4 4 0 0 0 2.5 2.5l4.1 1.4-4.1 1.4a4 4 0 0 0-2.5 2.5L12 18.7l-1.4-4.2A4 4 0 0 0 8.1 12L4 10.6l4.1-1.4a4 4 0 0 0 2.5-2.5L12 2.5Z"/><path d="M19 16.8l.6 1.7c.2.6.7 1.1 1.3 1.3l1.6.6-1.6.5c-.6.2-1.1.7-1.3 1.3L19 24l-.6-1.8a2 2 0 0 0-1.2-1.3l-1.7-.5 1.7-.6c.6-.2 1-.7 1.2-1.3l.6-1.7Z"/></svg>',
    message: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M21 11.5a8.4 8.4 0 0 1-9 8.4 9.5 9.5 0 0 1-3.5-.9L3 21l1.7-5a8.5 8.5 0 1 1 16.3-4.5Z"/></svg>',
    close: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m6 6 12 12M18 6 6 18"/></svg>',
    chevron: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m6 9 6 6 6-6"/></svg>',
    send: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m22 2-7 20-4-9-9-4 20-7Z"/><path d="M22 2 11 13"/></svg>',
    search: '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-4-4"/></svg>',
    box: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m4 7 8-4 8 4-8 4-8-4Z"/><path d="m4 7 8 4 8-4v10l-8 4-8-4V7Z"/><path d="M12 11v10"/></svg>',
    bag: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 8h14l-1 13H6L5 8Z"/><path d="M9 9V6a3 3 0 0 1 6 0v3"/></svg>',
    shield: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 22s8-3.5 8-10V5l-8-3-8 3v7c0 6.5 8 10 8 10Z"/><path d="m9 12 2 2 4-4"/></svg>',
    wifi: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12.6a10.5 10.5 0 0 1 14 0M8.5 16a5.5 5.5 0 0 1 7 0"/><circle cx="12" cy="19" r="1"/></svg>',
    lock: '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="4" y="10" width="16" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3"/></svg>',
    check: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m5 12 4 4 10-10"/></svg>',
    x: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m6 6 12 12M18 6 6 18"/></svg>',
    arrow: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12h14M13 6l6 6-6 6"/></svg>',
  };

  const template = document.createElement("template");
  template.innerHTML = `
    <style>
      :host {
        --ep-accent: ${DEFAULT_ACCENT};
        --ep-accent-rgb: 198,255,61;
        --ep-ink: #370813;
        --ep-muted: #6c4a46;
        --ep-line: rgba(55,8,19,.09);
        position: fixed;
        z-index: 2147483000;
        font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
        color: var(--ep-ink);
        text-rendering: optimizeLegibility;
        -webkit-font-smoothing: antialiased;
      }

      :host([position="bottom-right"]), :host(:not([position])) { right: 22px; bottom: 22px; }
      :host([position="bottom-left"]) { left: 22px; bottom: 22px; }
      *, *::before, *::after { box-sizing: border-box; }
      button, textarea { font: inherit; }
      button { -webkit-tap-highlight-color: transparent; }
      svg { width: 1em; height: 1em; fill: none; stroke: currentColor; stroke-width: 1.85; stroke-linecap: round; stroke-linejoin: round; }

      .root { position: relative; }
      .launcher-wrap { display: flex; align-items: center; gap: 10px; justify-content: flex-end; }
      :host([position="bottom-left"]) .launcher-wrap { flex-direction: row-reverse; }

      .teaser {
        max-width: 240px;
        border: 1px solid rgba(255,250,242,.78);
        border-radius: 16px;
        padding: 10px 13px;
        background: rgba(255,250,242,.94);
        box-shadow: 0 14px 36px rgba(55,8,19,.14);
        backdrop-filter: blur(18px);
        color: #33382f;
        font-size: 12px;
        font-weight: 650;
        line-height: 1.35;
        opacity: 1;
        transform: translateY(0);
        transition: .2s ease;
      }
      .root.open .teaser { opacity: 0; transform: translateY(5px); pointer-events: none; }

      .launcher {
        position: relative;
        width: 62px;
        height: 62px;
        display: grid;
        place-items: center;
        border: 1px solid rgba(255,250,242,.72);
        border-radius: 21px;
        padding: 0;
        background: radial-gradient(circle at 32% 22%, #fff1d6 0, var(--ep-accent) 37%, #f2bf6c 100%);
        color: #370813;
        box-shadow: 0 18px 42px rgba(55,8,19,.24), 0 8px 24px rgba(var(--ep-accent-rgb),.22), inset 0 1px 0 rgba(255,250,242,.8);
        cursor: pointer;
        transition: transform .2s ease, box-shadow .2s ease;
      }
      .launcher:hover { transform: translateY(-3px) scale(1.02); box-shadow: 0 23px 48px rgba(55,8,19,.28), 0 10px 30px rgba(var(--ep-accent-rgb),.28); }
      .launcher::before, .launcher::after { content: ""; position: absolute; inset: -6px; border: 1px solid rgba(var(--ep-accent-rgb),.25); border-radius: 26px; animation: ep-pulse 2.7s ease-out infinite; }
      .launcher::after { inset: -12px; opacity: .45; animation-delay: .7s; }
      .root.open .launcher::before, .root.open .launcher::after { display: none; }
      .launcher-icon { width: 27px; height: 27px; transition: transform .22s ease, opacity .16s ease; }
      .launcher .close-icon { position: absolute; opacity: 0; transform: scale(.6) rotate(-45deg); }
      .root.open .launcher .message-icon { opacity: 0; transform: scale(.6) rotate(45deg); }
      .root.open .launcher .close-icon { opacity: 1; transform: scale(1) rotate(0); }
      .launcher-badge { position: absolute; top: -5px; right: -4px; min-width: 20px; height: 20px; display: none; place-items: center; border: 2px solid #fffaf2; border-radius: 999px; padding: 0 5px; background: #370813; color: #fffaf2; font-size: 9px; font-weight: 800; }
      .launcher-badge.show { display: grid; }

      .panel {
        position: absolute;
        right: 0;
        bottom: 78px;
        width: min(410px, calc(100vw - 28px));
        height: min(680px, calc(100vh - 116px));
        display: grid;
        grid-template-rows: auto minmax(0,1fr) auto auto;
        overflow: hidden;
        border: 1px solid rgba(255,250,242,.72);
        border-radius: 28px;
        background: linear-gradient(180deg, rgba(255,250,242,.995), rgba(252,242,225,.99));
        box-shadow: 0 35px 90px rgba(55,8,19,.22), 0 10px 30px rgba(55,8,19,.12), inset 0 1px 0 rgba(255,250,242,.9);
        opacity: 0;
        visibility: hidden;
        transform: translateY(18px) scale(.965);
        transform-origin: 92% 100%;
        transition: opacity .22s ease, transform .28s cubic-bezier(.2,.8,.2,1), visibility .22s ease;
      }
      :host([position="bottom-left"]) .panel { left: 0; right: auto; transform-origin: 8% 100%; }
      .root.open .panel { opacity: 1; visibility: visible; transform: translateY(0) scale(1); }

      .header {
        position: relative;
        min-height: 92px;
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 14px;
        overflow: hidden;
        padding: 18px;
        background: radial-gradient(circle at 12% 4%, rgba(var(--ep-accent-rgb),.18), transparent 31%), linear-gradient(135deg,#370813 0%,#570f1f 72%,#370813 100%);
        color: #fffaf2;
      }
      .header::after { content: ""; position: absolute; right: -65px; bottom: -96px; width: 210px; height: 210px; border: 1px solid rgba(var(--ep-accent-rgb),.13); border-radius: 50%; box-shadow: 0 0 0 24px rgba(var(--ep-accent-rgb),.035), 0 0 0 52px rgba(var(--ep-accent-rgb),.025); }
      .identity { position: relative; z-index: 1; display: flex; align-items: center; gap: 12px; min-width: 0; }
      .mark { position: relative; width: 49px; height: 49px; flex: 0 0 auto; display: grid; place-items: center; border: 1px solid rgba(var(--ep-accent-rgb),.22); border-radius: 16px; background: radial-gradient(circle at 35% 25%,#fff1d6,var(--ep-accent) 42%,#f2bf6c 100%); color: #370813; box-shadow: 0 10px 28px rgba(var(--ep-accent-rgb),.15), inset 0 1px 0 rgba(255,250,242,.75); }
      .mark svg { width: 23px; height: 23px; stroke-width: 1.5; }
      .mark::after { content:""; position:absolute; inset:6px; border:1px solid rgba(55,8,19,.13); border-radius:11px; transform:rotate(12deg); }
      .name-row { display: flex; align-items: center; gap: 7px; }
      .name-row strong { font-size: 16px; font-weight: 850; letter-spacing: -.035em; white-space: nowrap; }
      .ai-pill { min-height: 20px; display: inline-flex; align-items: center; border: 1px solid rgba(var(--ep-accent-rgb),.23); border-radius: 999px; padding: 0 7px; background: rgba(var(--ep-accent-rgb),.1); color: var(--ep-accent); font-size: 9px; font-weight: 850; letter-spacing: .08em; }
      .status { margin-top: 5px; display: flex; align-items: center; gap: 6px; color: rgba(255,250,242,.64); font-size: 10px; font-weight: 650; }
      .status-dot { width: 7px; height: 7px; border-radius: 50%; background: var(--ep-accent); box-shadow: 0 0 0 4px rgba(var(--ep-accent-rgb),.1); }
      .minimize { position: relative; z-index: 2; width: 38px; height: 38px; display: grid; place-items: center; border: 1px solid rgba(255,250,242,.11); border-radius: 12px; padding: 0; background: rgba(255,250,242,.07); color: rgba(255,250,242,.9); cursor:pointer; }
      .minimize:hover { background: rgba(255,250,242,.13); }

      .messages { min-height: 0; overflow-y: auto; overscroll-behavior: contain; padding: 15px 15px 19px; scrollbar-width: thin; scrollbar-color: #d7dad1 transparent; }
      .ambient { position: relative; display:flex; align-items:flex-start; justify-content:space-between; gap:12px; overflow:hidden; margin-bottom:18px; border:1px solid #e5e8df; border-radius:18px; padding:14px; background: radial-gradient(circle at 95% 10%,rgba(var(--ep-accent-rgb),.28),transparent 30%),linear-gradient(145deg,#fcf2e1,#fffaf2 68%); }
      .ambient-kicker { display:flex; align-items:center; gap:5px; color:#89481e; font-size:9px; font-weight:850; letter-spacing:.1em; text-transform:uppercase; }
      .ambient strong { display:block; margin-top:5px; font-size:13px; font-weight:820; letter-spacing:-.02em; }
      .ambient p { margin:5px 0 0; color:#6c4a46; font-size:11px; line-height:1.55; }
      .ambient-icon { width:32px; height:32px; flex:0 0 auto; display:grid; place-items:center; border:1px solid rgba(55,8,19,.08); border-radius:11px; background:rgba(255,250,242,.76); color:#f2bf6c; }

      .row { width:100%; display:flex; align-items:flex-end; gap:8px; margin-top:12px; }
      .row.user { justify-content:flex-end; }
      .avatar { width:30px; height:30px; flex:0 0 auto; display:grid; place-items:center; border:1px solid rgba(var(--ep-accent-rgb),.22); border-radius:10px; background:linear-gradient(145deg,#fff1d6,var(--ep-accent)); color:#370813; }
      .avatar svg { width:14px; height:14px; }
      .stack { max-width:82%; display:grid; gap:5px; }
      .user .stack { justify-items:end; }
      .meta { display:flex; align-items:center; gap:5px; padding-left:3px; color:#6c4a46; font-size:9px; font-weight:760; letter-spacing:.035em; text-transform:uppercase; }
      .bubble { border:1px solid #e4e7df; border-radius:17px 17px 17px 5px; padding:10px 12px; background:#fffaf2; box-shadow:0 7px 20px rgba(55,8,19,.045); color:#570f1f; font-size:12px; line-height:1.58; white-space:pre-wrap; overflow-wrap:anywhere; }
      .user .bubble { border-color:#570f1f; border-radius:17px 17px 5px 17px; background:#370813; color:#fffaf2; box-shadow:0 8px 22px rgba(55,8,19,.14); }
      .bubble.welcome { background:linear-gradient(145deg,#fffaf2,#fcf2e1); }

      .action-card { margin-top:5px; overflow:hidden; border:1px solid #dfe4d9; border-radius:16px; background:#fffaf2; box-shadow:0 10px 25px rgba(55,8,19,.05); }
      .action-head { display:flex; align-items:flex-start; gap:9px; padding:11px 12px; background:#fcf2e1; }
      .action-icon { width:28px; height:28px; display:grid; place-items:center; border-radius:9px; background:rgba(var(--ep-accent-rgb),.35); color:#89481e; }
      .action-head strong { display:block; font-size:11px; font-weight:820; }
      .action-head p { margin:3px 0 0; color:#6c4a46; font-size:10px; line-height:1.4; }
      .action-buttons { display:grid; grid-template-columns:1fr 1fr; gap:8px; padding:9px; }
      .action-buttons button { min-height:38px; border-radius:11px; border:1px solid #e2e5dd; background:#fffaf2; color:#383d34; font-size:11px; font-weight:780; cursor:pointer; }
      .action-buttons .confirm { border-color:#370813; background:#370813; color:#fffaf2; }
      .action-buttons button:disabled { opacity:.5; cursor:not-allowed; }

      .typing { display:flex; align-items:center; gap:4px; min-width:54px; min-height:35px; border:1px solid #e4e7df; border-radius:15px 15px 15px 5px; padding:0 12px; background:#fffaf2; }
      .typing span { width:5px; height:5px; border-radius:50%; background:#6c4a46; animation:ep-bounce 1.15s infinite ease-in-out; }
      .typing span:nth-child(2){animation-delay:.13s}.typing span:nth-child(3){animation-delay:.26s}

      .quick { display:flex; gap:7px; overflow-x:auto; padding:10px 12px 9px; border-top:1px solid #eed8bb; scrollbar-width:none; background:rgba(255,250,242,.9); }
      .quick::-webkit-scrollbar { display:none; }
      .quick button { flex:0 0 auto; min-height:34px; display:inline-flex; align-items:center; gap:6px; border:1px solid #e0e4da; border-radius:999px; padding:0 10px; background:#fffaf2; color:#6c4a46; font-size:10px; font-weight:750; cursor:pointer; }
      .quick button:hover { border-color:#c9d0be; transform:translateY(-1px); }
      .quick svg { width:13px; height:13px; color:#89481e; }

      .composer-wrap { padding:0 12px 11px; background:#fffaf2; }
      .composer { display:flex; align-items:flex-end; gap:8px; border:1px solid #dfe3d8; border-radius:17px; padding:7px 7px 7px 12px; background:#fffaf2; box-shadow:inset 0 1px 0 #fffaf2; transition:border-color .18s ease, box-shadow .18s ease; }
      .composer:focus-within { border-color:rgba(var(--ep-accent-rgb),.88); box-shadow:0 0 0 3px rgba(var(--ep-accent-rgb),.14); }
      textarea { width:100%; min-height:36px; max-height:100px; resize:none; border:0; outline:0; padding:8px 0 5px; background:transparent; color:#570f1f; font-size:12px; line-height:1.45; }
      textarea::placeholder { color:#6c4a46; }
      .send { width:39px; height:39px; flex:0 0 auto; display:grid; place-items:center; border:0; border-radius:12px; padding:0; background:#370813; color:#fffaf2; cursor:pointer; transition:transform .18s ease, background .18s ease; }
      .send:hover { transform:translateY(-1px); background:#570f1f; }
      .send:disabled { opacity:.42; cursor:not-allowed; transform:none; }
      .send svg { width:16px; height:16px; }
      .footer { display:flex; align-items:center; justify-content:center; gap:5px; padding:0 12px 10px; background:#fffaf2; color:#6c4a46; font-size:8.5px; font-weight:650; }
      .footer svg { width:10px; height:10px; }
      .error { margin:0 12px 8px; border:1px solid #f1c9c5; border-radius:10px; padding:8px 10px; background:#fcf2e1; color:#a63c32; font-size:10px; line-height:1.4; }

      @keyframes ep-pulse { 0% { transform:scale(.92); opacity:.72; } 70%,100% { transform:scale(1.18); opacity:0; } }
      @keyframes ep-bounce { 0%,60%,100%{ transform:translateY(0); opacity:.55 } 30%{ transform:translateY(-4px); opacity:1 } }

      @media (max-width: 560px) {
        :host, :host([position="bottom-right"]), :host([position="bottom-left"]) { right: 12px; left: auto; bottom: 12px; }
        .teaser { display:none; }
        .launcher { width:58px; height:58px; border-radius:19px; }
        .panel { position:fixed; inset:8px; width:auto; height:auto; max-width:none; border-radius:24px; transform-origin:95% 100%; }
        .root.open .panel { transform:none; }
        .header { min-height:86px; padding:16px; }
        .messages { padding-inline:12px; }
        .stack { max-width:86%; }
      }

      @media (prefers-reduced-motion: reduce) {
        *, *::before, *::after { animation-duration:.01ms !important; animation-iteration-count:1 !important; transition-duration:.01ms !important; scroll-behavior:auto !important; }
      }
    </style>

    <div class="root">
      <section class="panel" role="dialog" aria-label="EngagePilot customer assistant" aria-hidden="true">
        <header class="header">
          <div class="identity">
            <div class="mark">${ICONS.spark}</div>
            <div>
              <div class="name-row"><strong class="brand-name">EngagePilot</strong><span class="ai-pill">AI AGENT</span></div>
              <div class="status"><span class="status-dot"></span><span class="status-text">Ready to help</span></div>
            </div>
          </div>
          <button class="minimize" type="button" aria-label="Minimize EngagePilot">${ICONS.chevron}</button>
        </header>

        <main class="messages" aria-live="polite">
          <div class="ambient">
            <div>
              <div class="ambient-kicker">${ICONS.spark}<span>Shopping copilot</span></div>
              <strong>Ask. Decide. Get it done.</strong>
              <p>Products, stock, policies, orders and store actions — in one conversation.</p>
            </div>
            <span class="ambient-icon">${ICONS.wifi}</span>
          </div>
          <div class="thread"></div>
        </main>

        <div class="quick" aria-label="Quick actions"></div>

        <div>
          <div class="error" hidden></div>
          <div class="composer-wrap">
            <form class="composer">
              <textarea maxlength="${MAX_MESSAGE_LENGTH}" rows="1" aria-label="Message EngagePilot" placeholder="Ask about products, stock, orders…"></textarea>
              <button class="send" type="submit" aria-label="Send message">${ICONS.send}</button>
            </form>
          </div>
          <div class="footer">${ICONS.lock}<span>Powered securely by EngagePilot</span></div>
        </div>
      </section>

      <div class="launcher-wrap">
        <div class="teaser">Ask Zarposh AI ✨</div>
        <button class="launcher" type="button" aria-label="Open EngagePilot" aria-expanded="false">
          <span class="launcher-icon message-icon">${ICONS.message}</span>
          <span class="launcher-icon close-icon">${ICONS.close}</span>
          <span class="launcher-badge">1</span>
        </button>
      </div>
    </div>
  `;

  function makeId(prefix) {
    return `${prefix}-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
  }

  function normalizeUrl(value) {
    return String(value || "").trim().replace(/\/$/, "");
  }

  function parseBoolean(value, fallback) {
    if (value == null || value === "") return fallback;
    return !["0", "false", "no", "off"].includes(String(value).toLowerCase());
  }

  function hexToRgb(hex) {
    const raw = String(hex || "").trim().replace(/^#/, "");
    const normalized = raw.length === 3 ? raw.split("").map((x) => x + x).join("") : raw;
    if (!/^[0-9a-f]{6}$/i.test(normalized)) return [198, 255, 61];
    return [parseInt(normalized.slice(0, 2), 16), parseInt(normalized.slice(2, 4), 16), parseInt(normalized.slice(4, 6), 16)];
  }

  function safeText(value, fallback) {
    const normalized = String(value == null ? "" : value).trim();
    return normalized || fallback;
  }

  class EngagePilotWidget extends HTMLElement {
    static get observedAttributes() {
      return [
        "accent", "brand-name", "position", "customer-name", "bridge-url",
        "connection-id", "identity-bridge-url", "auth-token-storage-key",
        "refresh-token-storage-key", "authenticated-user-storage-key",
        "auth-refresh-url", "exclude-paths", "debug", "demo"
      ];
    }

    constructor() {
      super();
      this.attachShadow({ mode: "open" });
      this.shadowRoot.appendChild(template.content.cloneNode(true));
      this.messages = [];
      this.pendingAction = null;
      this.isSending = false;
      this.sessionToken = null;
      this.sessionId = null;
      this.identityMode = "unknown";
      this.sessionExpiresAt = null;
      this.boundMerchantAccessToken = null;
      this.lastIdentityError = null;
      this.identitySyncPromise = null;
      this.publicConfig = null;
      this.quickActions = QUICK_ACTIONS.slice();
      this.publicWelcomeMessage = null;
      this.boundOutsideKey = this.onDocumentKeydown.bind(this);
      this.boundNavigationChange = this.onNavigationChange.bind(this);
      this.boundWindowFocus = this.onWindowFocus.bind(this);
      this.boundStorageChange = this.onStorageChange.bind(this);
    }

    connectedCallback() {
      this.cacheElements();
      this.applyConfiguration();
      this.bindEvents();
      this.updateRouteVisibility();
      window.addEventListener("keydown", this.boundOutsideKey);
      window.addEventListener("popstate", this.boundNavigationChange);
      window.addEventListener("hashchange", this.boundNavigationChange);
      window.addEventListener("engagepilot:navigation", this.boundNavigationChange);
      window.addEventListener("focus", this.boundWindowFocus);
      window.addEventListener("storage", this.boundStorageChange);

      this.loadPublicConfiguration()
        .catch(() => null)
        .finally(async () => {
          await this.syncIdentity({ allowRefresh: true }).catch(() => false);
          this.renderQuickActions();
          if (!this.messages.length) {
            this.addMessage({ role: "assistant", type: "welcome", text: this.welcomeText() });
          }
          this.dispatchEvent(new CustomEvent("engagepilot:ready", { detail: { version: VERSION }, bubbles: true, composed: true }));
        });
    }

    disconnectedCallback() {
      window.removeEventListener("keydown", this.boundOutsideKey);
      window.removeEventListener("popstate", this.boundNavigationChange);
      window.removeEventListener("hashchange", this.boundNavigationChange);
      window.removeEventListener("engagepilot:navigation", this.boundNavigationChange);
      window.removeEventListener("focus", this.boundWindowFocus);
      window.removeEventListener("storage", this.boundStorageChange);
    }

    attributeChangedCallback(name) {
      if (!this.isConnected) return;
      this.applyConfiguration();
      if (name === "exclude-paths") this.updateRouteVisibility();
    }

    cacheElements() {
      const $ = (selector) => this.shadowRoot.querySelector(selector);
      this.root = $(".root");
      this.panel = $(".panel");
      this.launcher = $(".launcher");
      this.minimize = $(".minimize");
      this.thread = $(".thread");
      this.messagesEl = $(".messages");
      this.quickEl = $(".quick");
      this.form = $(".composer");
      this.textarea = $("textarea");
      this.sendButton = $(".send");
      this.errorEl = $(".error");
      this.brandEl = $(".brand-name");
      this.statusEl = $(".status-text");
    }

    applyConfiguration() {
      const accent = safeText(this.getAttribute("accent"), DEFAULT_ACCENT);
      const rgb = hexToRgb(accent);
      this.style.setProperty("--ep-accent", accent);
      this.style.setProperty("--ep-accent-rgb", rgb.join(","));
      if (this.brandEl) this.brandEl.textContent = safeText(this.getAttribute("brand-name"), "EngagePilot");
    }

    bindEvents() {
      this.launcher.addEventListener("click", () => this.toggle());
      this.minimize.addEventListener("click", () => this.close());
      this.form.addEventListener("submit", (event) => {
        event.preventDefault();
        this.submit(this.textarea.value);
      });
      this.textarea.addEventListener("input", () => this.autoResize());
      this.textarea.addEventListener("keydown", (event) => {
        if (event.key === "Enter" && !event.shiftKey) {
          event.preventDefault();
          this.submit(this.textarea.value);
        }
      });
    }

    onDocumentKeydown(event) {
      if (event.key === "Escape" && this.root && this.root.classList.contains("open")) this.close();
    }

    onNavigationChange() {
      this.updateRouteVisibility();
      if (!this.isExcludedCurrentPath()) {
        this.syncIdentity({ allowRefresh: true }).catch(() => false);
      }
    }

    onWindowFocus() {
      if (!this.isExcludedCurrentPath()) {
        this.syncIdentity({ allowRefresh: true }).catch(() => false);
      }
    }

    onStorageChange(event) {
      const accessKey = this.authTokenStorageKey();
      const refreshKey = this.refreshTokenStorageKey();
      if (!event || event.key == null || event.key === accessKey || event.key === refreshKey) {
        this.syncIdentity({ allowRefresh: true, force: true }).catch(() => false);
      }
    }

    excludedPaths() {
      const configured = safeText(this.getAttribute("exclude-paths"), "");
      const values = configured
        ? configured.split(",").map((value) => value.trim()).filter(Boolean)
        : DEFAULT_EXCLUDED_PATHS;
      return values.map((value) => value.startsWith("/") ? value : `/${value}`);
    }

    isExcludedCurrentPath() {
      const pathname = String(window.location.pathname || "/");
      return this.excludedPaths().some((path) => {
        if (path === "/") return pathname === "/";
        return pathname === path || pathname.startsWith(`${path}/`);
      });
    }

    updateRouteVisibility() {
      const hidden = this.isExcludedCurrentPath();
      this.style.display = hidden ? "none" : "";
      if (hidden && this.root?.classList.contains("open")) this.close();
    }

    debugEnabled() {
      return parseBoolean(this.getAttribute("debug"), false);
    }

    debugLog(...args) {
      if (this.debugEnabled() && typeof console !== "undefined") {
        console.info("[EngagePilot Widget]", ...args);
      }
    }

    authTokenStorageKey() {
      return safeText(this.getAttribute("auth-token-storage-key"), "access_token");
    }

    refreshTokenStorageKey() {
      return safeText(this.getAttribute("refresh-token-storage-key"), "refresh_token");
    }

    authenticatedUserStorageKey() {
      return safeText(this.getAttribute("authenticated-user-storage-key"), "authenticated_user");
    }

    storageGet(key) {
      if (!key) return null;
      try {
        return window.localStorage.getItem(key);
      } catch (_) {
        return null;
      }
    }

    storageSet(key, value) {
      if (!key || value == null || value === "") return;
      try {
        window.localStorage.setItem(key, String(value));
      } catch (_) { /* storage may be unavailable */ }
    }

    merchantAccessToken() {
      return this.storageGet(this.authTokenStorageKey());
    }

    merchantRefreshToken() {
      return this.storageGet(this.refreshTokenStorageKey());
    }

    sessionIsExpired() {
      if (!this.sessionExpiresAt) return false;
      const timestamp = Date.parse(this.sessionExpiresAt);
      if (!Number.isFinite(timestamp)) return false;
      return timestamp <= Date.now() + 30000;
    }

    setIdentityStatus(text) {
      if (this.statusEl) this.statusEl.textContent = text;
    }

    clearEngagePilotSession({ reason = "session_reset" } = {}) {
      this.debugLog("Clearing session", reason);
      this.sessionToken = null;
      this.sessionId = null;
      this.sessionExpiresAt = null;
      this.boundMerchantAccessToken = null;
      this.identityMode = "unknown";
      this.renderQuickActions();
    }

    recordIdentityError(message, statusCode = null) {
      const safeMessage = safeText(message, "Customer identity could not be synchronized.");
      this.lastIdentityError = { message: safeMessage, statusCode, at: new Date().toISOString() };
      this.debugLog("Identity sync failed", { statusCode, message: safeMessage });
      this.setIdentityStatus(this.merchantAccessToken() ? "Account sync needed" : "Ready to help");
      this.dispatchEvent(new CustomEvent("engagepilot:identity-error", {
        detail: { statusCode, message: safeMessage },
        bubbles: true,
        composed: true,
      }));
    }

    applySessionPayload(payload, fallbackMode = "guest", merchantAccessToken = null) {
      const normalized = payload && typeof payload === "object" ? payload : {};
      const sessionToken = normalized.customer_session_token || normalized.session_token || null;
      const sessionId = normalized.session_id || normalized.conversation_id || null;
      if (!sessionToken || !sessionId) return false;

      this.sessionToken = sessionToken;
      this.sessionId = sessionId;
      this.sessionExpiresAt = normalized.expires_at || null;
      this.identityMode = normalized.identity_mode || fallbackMode;
      this.lastIdentityError = null;
      this.boundMerchantAccessToken = this.identityMode === "verified"
        ? (merchantAccessToken || this.merchantAccessToken())
        : null;

      const customer = normalized.customer;
      if (this.identityMode === "verified" && customer && typeof customer === "object") {
        const customerName = safeText(customer.name, "");
        if (customerName && !this.hasAttribute("customer-name")) this.setAttribute("customer-name", customerName);
      }

      this.setIdentityStatus(this.identityMode === "verified" ? "Signed in · ready to help" : "Ready to help");
      this.renderQuickActions();
      this.dispatchEvent(new CustomEvent("engagepilot:identity", {
        detail: { identityMode: this.identityMode, sessionId: this.sessionId },
        bubbles: true,
        composed: true,
      }));
      return true;
    }

    async refreshMerchantAccessToken() {
      const refreshUrl = String(this.getAttribute("auth-refresh-url") || "").trim();
      const refreshToken = this.merchantRefreshToken();
      if (!refreshUrl || !refreshToken) return null;

      const response = await fetch(refreshUrl, {
        method: "POST",
        credentials: "omit",
        headers: {
          "Content-Type": "application/json",
          "Accept": "application/json",
        },
        body: JSON.stringify({ refresh: refreshToken }),
      });

      if (!response.ok) {
        this.debugLog("Merchant token refresh rejected", response.status);
        return null;
      }

      const payload = await response.json();
      const access = safeText(payload.access, "");
      if (!access) return null;

      this.storageSet(this.authTokenStorageKey(), access);
      if (payload.refresh) this.storageSet(this.refreshTokenStorageKey(), payload.refresh);
      if (payload.user && typeof payload.user === "object") {
        this.storageSet(this.authenticatedUserStorageKey(), JSON.stringify(payload.user));
      }
      return access;
    }

    async requestVerifiedSession(accessToken) {
      const rawIdentityBridgeUrl = String(this.getAttribute("identity-bridge-url") || "").trim();
      if (!rawIdentityBridgeUrl || !accessToken) return { ok: false, unavailable: true };
      const identityEndpoint = `${rawIdentityBridgeUrl.replace(/\/+$/, "")}/`;

      const response = await fetch(identityEndpoint, {
        method: "POST",
        credentials: "omit",
        headers: {
          "Content-Type": "application/json",
          "Accept": "application/json",
          "Authorization": `Bearer ${accessToken}`,
        },
        body: JSON.stringify({
          preferred_language: "auto",
          page: { url: location.href, title: document.title },
        }),
      });

      if (response.ok) {
        return { ok: true, payload: await response.json() };
      }

      let detail = "Customer identity bridge rejected the session request.";
      try {
        const payload = await response.json();
        detail = payload.detail || payload.message || detail;
      } catch (_) { /* keep safe default */ }
      return { ok: false, status: response.status, detail };
    }

    async tryVerifiedSession({ allowRefresh = true, force = false } = {}) {
      const identityBridgeUrl = String(this.getAttribute("identity-bridge-url") || "").trim();
      if (!identityBridgeUrl) return false;

      let accessToken = this.merchantAccessToken();

      if (!accessToken) {
        if (this.identityMode === "verified") this.clearEngagePilotSession({ reason: "merchant_logged_out" });
        this.setIdentityStatus("Ready to help");
        return false;
      }

      const tokenChanged = Boolean(
        this.boundMerchantAccessToken && this.boundMerchantAccessToken !== accessToken
      );

      if (
        !force
        && this.identityMode === "verified"
        && this.sessionToken
        && this.sessionId
        && !this.sessionIsExpired()
        && !tokenChanged
      ) {
        return true;
      }

      if (this.identityMode === "verified" && (this.sessionIsExpired() || tokenChanged || force)) {
        this.clearEngagePilotSession({ reason: tokenChanged ? "merchant_token_changed" : "verified_session_refresh" });
      }

      let result = await this.requestVerifiedSession(accessToken);

      if (!result.ok && result.status === 401 && allowRefresh) {
        const refreshedAccessToken = await this.refreshMerchantAccessToken().catch(() => null);
        if (refreshedAccessToken) {
          accessToken = refreshedAccessToken;
          result = await this.requestVerifiedSession(accessToken);
        }
      }

      if (!result.ok) {
        if (!result.unavailable) this.recordIdentityError(result.detail, result.status || null);
        return false;
      }

      return this.applySessionPayload(result.payload, "verified", accessToken);
    }

    async syncIdentity(options = {}) {
      if (this.identitySyncPromise) return this.identitySyncPromise;
      this.identitySyncPromise = this.tryVerifiedSession(options)
        .finally(() => { this.identitySyncPromise = null; });
      return this.identitySyncPromise;
    }

    welcomeText() {
      const name = safeText(this.getAttribute("customer-name"), "");
      if (this.publicWelcomeMessage) return this.publicWelcomeMessage;
      return name
        ? `Hi ${name} 👋 I’m EngagePilot. I can help you find products, check live stock, understand store policies, and help with your orders.`
        : "Hi 👋 I’m EngagePilot. I can help you discover products, check live stock, answer store questions, and guide you through store actions.";
    }

    async loadPublicConfiguration() {
      const bridgeUrl = normalizeUrl(this.getAttribute("bridge-url"));
      const connectionId = safeText(this.getAttribute("connection-id"), "");
      const demo = parseBoolean(this.getAttribute("demo"), !bridgeUrl);
      if (!bridgeUrl || !connectionId || demo) return;

      const response = await fetch(`${bridgeUrl}/config/${encodeURIComponent(connectionId)}`, {
        method: "GET",
        credentials: "omit",
        headers: { "Accept": "application/json" },
      });
      if (!response.ok) return;

      const config = await response.json();
      this.publicConfig = config;
      this.publicWelcomeMessage = safeText(config.welcome_message, "") || null;

      if (!this.hasAttribute("brand-name") && config.brand_name) {
        this.setAttribute("brand-name", String(config.brand_name));
      }
      if (!this.hasAttribute("accent") && config.accent) {
        this.setAttribute("accent", String(config.accent));
      }
      if (!this.hasAttribute("position") && (config.position === "bottom-left" || config.position === "bottom-right")) {
        this.setAttribute("position", config.position);
      }

      if (Array.isArray(config.quick_actions) && config.quick_actions.length) {
        this.quickActions = config.quick_actions
          .filter((action) => action && action.label && action.prompt)
          .slice(0, 7)
          .map((action) => ({
            label: String(action.label),
            message: String(action.prompt),
            icon: "spark",
          }));

        if (config.authenticated_customer_capabilities === true) {
          this.quickActions.push({
            label: "My orders",
            message: "Show me my recent orders.",
            icon: "bag",
            requiresCustomer: true,
          });
        }
      }

      this.applyConfiguration();
    }

    open() {
      if (this.isExcludedCurrentPath()) return;
      this.syncIdentity({ allowRefresh: true }).catch(() => false);
      this.root.classList.add("open");
      this.panel.setAttribute("aria-hidden", "false");
      this.launcher.setAttribute("aria-expanded", "true");
      setTimeout(() => this.textarea.focus(), 120);
      this.dispatchEvent(new CustomEvent("engagepilot:open", { bubbles: true, composed: true }));
    }

    close() {
      this.root.classList.remove("open");
      this.panel.setAttribute("aria-hidden", "true");
      this.launcher.setAttribute("aria-expanded", "false");
      this.dispatchEvent(new CustomEvent("engagepilot:close", { bubbles: true, composed: true }));
    }

    toggle() {
      this.root.classList.contains("open") ? this.close() : this.open();
    }

    renderQuickActions() {
      this.quickEl.textContent = "";
      (this.quickActions || QUICK_ACTIONS).forEach((action) => {
        if (action.requiresCustomer && this.identityMode !== "verified") return;
        const button = document.createElement("button");
        button.type = "button";
        button.innerHTML = `${ICONS[action.icon] || ICONS.spark}<span>${action.label}</span>`;
        button.addEventListener("click", () => this.submit(action.message));
        this.quickEl.appendChild(button);
      });
    }

    autoResize() {
      this.textarea.style.height = "auto";
      this.textarea.style.height = `${Math.min(this.textarea.scrollHeight, 100)}px`;
    }

    setError(message) {
      const text = String(message || "").trim();
      this.errorEl.hidden = !text;
      this.errorEl.textContent = text;
    }

    addMessage(message) {
      const item = {
        id: message.id || makeId(message.role || "message"),
        role: message.role || "assistant",
        type: message.type || "text",
        text: String(message.text || ""),
        capabilityKey: message.capabilityKey || null,
        zpLine: message.zpLine || null,
        zpAccount: message.zpAccount || null,
        zpFocus: message.zpFocus || null,
        zpItems: message.zpItems || [],
        route: message.route || null,
        action: message.action || null,
      };
      this.messages.push(item);
      this.renderMessage(item);
      this.scrollToBottom();
      return item;
    }

    renderMessage(message) {
      const row = document.createElement("div");
      row.className = `row ${message.role === "user" ? "user" : "assistant"}`;
      row.dataset.messageId = message.id;

      if (message.role !== "user") {
        const avatar = document.createElement("span");
        avatar.className = "avatar";
        avatar.innerHTML = ICONS.spark;
        row.appendChild(avatar);
      }

      const stack = document.createElement("div");
      stack.className = "stack";

      if (message.capabilityKey) {
        const meta = document.createElement("div");
        meta.className = "meta";
        meta.innerHTML = `${ICONS.spark}<span>${message.capabilityKey.replaceAll("_", " ").replaceAll(".", " · ")}</span>`;
        stack.appendChild(meta);
      }

      const bubble = document.createElement("div");
      bubble.className = `bubble${message.type === "welcome" ? " welcome" : ""}`;
      bubble.textContent = message.text;
      stack.appendChild(bubble);
      for(const product of message.zpItems || []) {
        const link=document.createElement('a');
        link.href='/products/'+encodeURIComponent(product.slug);
        link.target='_blank';
        link.rel='noopener';
        link.style.cssText='display:flex;align-items:center;gap:10px;padding:8px 12px;background:#fff8ed;color:#531422;border:1px solid #d7af72;border-radius:14px;text-decoration:none;font-weight:600;font-size:13px';
        const pics=Array.isArray(product.images)?product.images:[];
        const pic=(pics.find(x=>x.is_primary)||pics[0])?.image;
        if(pic) {
          try {
            const u=new URL(pic,new URL(catalogBase,location.origin));
            if(['http:','https:'].includes(u.protocol)){
              const img=document.createElement('img');
              img.src=u.href;img.alt='';img.style.cssText='width:42px;height:52px;border-radius:21px 21px 3px 3px;object-fit:contain;background:#440915';
              img.onerror=()=>img.remove();
              link.appendChild(img);
            }
          }catch{}
        }
        link.appendChild(document.createTextNode(product.name+' ↗'));
        stack.appendChild(link);
      }

      if (message.type === "confirmation" && message.action) {
        stack.appendChild(this.createConfirmationCard(message));
      }

      row.appendChild(stack);
      this.thread.appendChild(row);
    }

    createConfirmationCard(message) {
      const card = document.createElement("div");
      card.className = "action-card";
      card.innerHTML = `
        <div class="action-head">
          <span class="action-icon">${ICONS.shield}</span>
          <div><strong>Confirm this action</strong><p>${safeText(message.action.summary, "Review the requested store action before continuing.")}</p></div>
        </div>
        <div class="action-buttons">
          <button type="button" class="cancel">Cancel</button>
          <button type="button" class="confirm">Confirm</button>
        </div>`;

      const confirm = card.querySelector(".confirm");
      const cancel = card.querySelector(".cancel");
      const disable = () => { confirm.disabled = true; cancel.disabled = true; };
      confirm.addEventListener("click", async () => {
        disable();
        await this.resolveAction(message.action, "confirm");
      });
      cancel.addEventListener("click", async () => {
        disable();
        await this.resolveAction(message.action, "cancel");
      });
      return card;
    }

    showTyping() {
      if (this.shadowRoot.querySelector(".typing-row")) return;
      const row = document.createElement("div");
      row.className = "row assistant typing-row";
      row.innerHTML = `<span class="avatar">${ICONS.spark}</span><div class="typing"><span></span><span></span><span></span></div>`;
      this.thread.appendChild(row);
      this.scrollToBottom();
    }

    hideTyping() {
      this.shadowRoot.querySelector(".typing-row")?.remove();
    }

    scrollToBottom() {
      requestAnimationFrame(() => {
        this.messagesEl.scrollTop = this.messagesEl.scrollHeight;
      });
    }

    async submit(rawText) {
      const text = String(rawText || "").trim();
      if (!text || this.isSending) return;
      if (text.length > MAX_MESSAGE_LENGTH) {
        this.setError(`Keep your message under ${MAX_MESSAGE_LENGTH} characters.`);
        return;
      }

      this.setError("");
      this.textarea.value = "";
      this.autoResize();
      this.addMessage({ role: "user", type: "text", text });
      this.isSending = true;
      this.sendButton.disabled = true;
      this.showTyping();

      this.dispatchEvent(new CustomEvent("engagepilot:message", {
        detail: { message: text, connectionId: this.getAttribute("connection-id") || null },
        bubbles: true,
        composed: true,
      }));

      const service=serviceIntent(this,text);
      if(service){
        let reply;
        try{ reply=await serviceTurn(this,service,text); }
        catch(e){
          this.zpAfter=null;
          const status=e.response?.status;
          const orderError=String(e.response?.data?.order_id||'');
          const itemError=String(e.response?.data?.items||'');
          reply=status===400 && /return period has expired/i.test(orderError)?'Is order ki return window expire ho chuki hai.':
            status===400 && /available for return/i.test(itemError)?'Store ne request accept nahi ki. Is item ki requested quantity return ke liye available nahi hai. Return status check karein.':
            status===401||status===403||e.message==='login'?'Customer account se dobara sign in karein.':
            status===404?'Is account mein ye ID nahi mili.':
            status===400?'Store ne request accept nahi ki. Order status aur pehle se requested return quantity check karein.':
            'Result verify nahi hua. Repeat karne se pehle My Orders, Returns ya Tickets check karein.';
        }
        this.hideTyping();
        this.isSending=false;
        this.sendButton.disabled=false;
        this.addMessage({role:'assistant',type:'text',capabilityKey:'zarposh.service',text:reply});
        this.textarea.focus();
        return;
      }
      const support=supportIntent(this,text);
      if(support){
        const reviewBefore=this.zpDraft?.step==='review';
        if(this.zpPicker && (support==='stop' || support==='submit' || text.toLowerCase()==='edit ticket')){
          this.zpPicker.remove();this.zpPicker=null;
        }
        let reply;
        try {reply=await supportAnswer(this,support,text);}
        catch(e){
          if(support==='submit')this.zpDraft=null;
          const status=e.response?.status;
          if(status===401||status===403||e.message==='login'){
            this.zpDraft=null;
            reply='Sign in karke dobara try karein.';
          }else if(status===404)reply='Yeh record aapke account par nahi mila. ID check karein.';
          else reply=support==='submit'?'Ticket verify nahi hua. Dobara banane se pehle Open Tickets mein check karein.':'Details load nahi hui. Dobara try karein ya Cancel Ticket likhein.';
        }
        this.hideTyping();
        this.isSending=false;
        this.sendButton.disabled=false;
        this.addMessage({role:'assistant',type:'text',capabilityKey:'zarposh.support',text:reply});
        if(this.zpDraft?.step==='review' && !reviewBefore)evidencePicker(this);
        if(!this.zpDraft && this.zpPicker){this.zpPicker.remove();this.zpPicker=null}
        this.textarea.focus();
        return;
      }
      const guide = storeHelp(text);
      if (guide) {
        this.hideTyping();
        this.isSending = false;
        this.sendButton.disabled = false;
        this.addMessage({ role: "assistant", type: "text", text: guide });
        this.textarea.focus();
        return;
      }
      const destination = requestedStorePage(text);
      if (destination) {
        this.hideTyping();
        this.isSending = false;
        this.sendButton.disabled = false;
        this.addMessage({ role: "assistant", type: "text", text: `Opening the ${destination.label} page.` });
        if (destination.path==='/cart') {
          window.dispatchEvent(new CustomEvent('engagepilot:cart-changed',{detail:{resource:'cart'}}));
          this.close();
        }
        if (location.pathname + location.search !== destination.path) {
          const request = new CustomEvent("zarposh:open-page", {detail: destination.path, cancelable: true});
          if (window.dispatchEvent(request)) window.location.assign(destination.path);
          else if (destination.path==='/cart') setTimeout(()=>{
            if(location.pathname==='/cart') window.scrollTo(0,0);
          },100);
        } else if(destination.path==='/cart'){
          window.scrollTo(0,0);
        } else {
          this.textarea.focus();
        }
        return;
      }

      try {
        const command = cartRequest(text);
        if (command) {
          let answer;
          try {
            answer=await runStoreRequest(this,command);
          } catch (e) {
            const status=e.response?.status;
            const login=e.message==='login'||status===401||status===403;
            answer={text:login?'Pehle customer account mein sign in karein.':
              'Result verify nahi hua. Dobara request bhejne se pehle cart ya wishlist check karein.'};
          }
          this.hideTyping();
          this.addMessage({role:'assistant',type:'text',capabilityKey:'zarposh.'+command.kind,...answer});
          return;
        }
        const query = catalogBase && shoppingIntent(text);
        if(query) {
          const control = new AbortController();
          const timer=setTimeout(()=>control.abort(),12000);
          try {
            const answer=await advise(this,query,control.signal);
            this.hideTyping();
            this.addMessage({role:"assistant",type:"text",capabilityKey:"zarposh."+query.kind,...answer});
          } catch {
            this.hideTyping();
            this.addMessage({role:"assistant",type:"text",text:"Live catalog load nahi hua. Stock aur price verify karne ke liye dobara try karein."});
          } finally {clearTimeout(timer)}
          return;
        }
        const response = await this.sendToBridge(text);
        this.hideTyping();
        this.consumeResponse(response);
      } catch (error) {
        this.hideTyping();
        this.setError(error instanceof Error ? error.message : "EngagePilot could not process that request.");
      } finally {
        this.isSending = false;
        this.sendButton.disabled = false;
        this.textarea.focus();
      }
    }

    async ensureSession({ force = false } = {}) {
      if (await this.syncIdentity({ allowRefresh: true, force })) return;

      if (this.identityMode === "verified" && !this.merchantAccessToken()) {
        this.clearEngagePilotSession({ reason: "merchant_auth_missing" });
      }

      if (!force && this.sessionToken && this.sessionId && !this.sessionIsExpired()) return;
      if (this.sessionIsExpired()) this.clearEngagePilotSession({ reason: "widget_session_expired" });

      const bridgeUrl = normalizeUrl(this.getAttribute("bridge-url"));
      if (!bridgeUrl) return;

      const response = await fetch(`${bridgeUrl}/session`, {
        method: "POST",
        credentials: "omit",
        headers: { "Content-Type": "application/json", "Accept": "application/json" },
        body: JSON.stringify({ connection_id: this.getAttribute("connection-id") || null, page: { url: location.href, title: document.title } }),
      });
      if (!response.ok) throw new Error("Could not start a secure EngagePilot session.");
      this.applySessionPayload(await response.json(), "guest");
    }

    requiresVerifiedCustomerIntent(message) {
      const normalized = String(message || "").toLowerCase();
      return /\b(cart|basket|my orders?|order status|checkout|cancel my order|mera cart|meri cart|mere orders?|order mera)\b/.test(normalized);
    }

    async performWidgetChatRequest(bridgeUrl, message) {
      const headers = { "Content-Type": "application/json", "Accept": "application/json" };
      if (this.sessionToken) headers["X-EngagePilot-Customer-Token"] = this.sessionToken;
      return fetch(`${bridgeUrl}/chat`, {
        method: "POST",
        credentials: "omit",
        headers,
        body: JSON.stringify({
          connection_id: this.getAttribute("connection-id") || null,
          session_id: this.sessionId,
          message,
          page: { url: location.href, title: document.title },
        }),
      });
    }

    async sendToBridge(message) {
      const bridgeUrl = normalizeUrl(this.getAttribute("bridge-url"));
      const demo = parseBoolean(this.getAttribute("demo"), !bridgeUrl);

      if (demo || !bridgeUrl) return this.demoResponse(message);

      await this.ensureSession();

      if (
        this.identityMode !== "verified"
        && this.requiresVerifiedCustomerIntent(message)
        && this.merchantAccessToken()
        && this.lastIdentityError
      ) {
        throw new Error(
          `Your store account is signed in, but EngagePilot could not sync it (${this.lastIdentityError.statusCode || "identity error"}). Please refresh the page and try again.`
        );
      }

      let response = await this.performWidgetChatRequest(bridgeUrl, message);

      // A short-lived EngagePilot session may expire while the merchant
      // customer remains logged in. Re-bootstrap once and retry safely.
      if (response.status === 401) {
        this.clearEngagePilotSession({ reason: "gateway_session_rejected" });
        await this.ensureSession({ force: true });
        response = await this.performWidgetChatRequest(bridgeUrl, message);
      }

      if (!response.ok) {
        let detail = "The store assistant could not process that request.";
        try {
          const payload = await response.json();
          detail = payload.detail || payload.message || detail;
        } catch (_) { /* keep safe default */ }
        throw new Error(detail);
      }
      return response.json();
    }

    consumeResponse(payload) {
      const normalized = payload && typeof payload === "object" ? payload : {};
      const type = normalized.type || normalized.message_type || (normalized.confirmation_required ? "confirmation" : "text");
      const text = normalized.text || normalized.message || normalized.response || "Done.";
      const capabilityKey = normalized.capability_key || normalized.capabilityKey || null;
      const action = normalized.action || (normalized.confirmation_required ? {
        executionId: normalized.execution_id || null,
        summary: normalized.confirmation_message || text,
      } : null);

      this.addMessage({ role: "assistant", type, text, capabilityKey, route: normalized.route || null, action });
      this.notifyHostStateChange(normalized, capabilityKey);
    }

    notifyHostStateChange(payload, capabilityKey) {
      const cartMutations = new Set([
        "cart.add_item",
        "wishlist.move_to_cart",
        "cart.update_quantity",
        "cart.remove_item",
        "cart.clear",
        "checkout.place",
      ]);

      if (!cartMutations.has(capabilityKey)) return;

      const processingStatus = payload.processing_status || payload.status || null;
      const messageType = payload.message_type || payload.type || null;
      const confirmationRequired = payload.confirmation_required === true;

      if (confirmationRequired) return;
      if (processingStatus && !["completed", "succeeded", "success"].includes(String(processingStatus).toLowerCase())) return;
      if (messageType && !["action_result", "text"].includes(String(messageType).toLowerCase())) return;

      const detail = {
        source: "engagepilot-widget",
        resource: "cart",
        capabilityKey,
        connectionId: this.getAttribute("connection-id") || null,
        conversationId: payload.conversation_id || null,
        agentRunId: payload.agent_run_id || null,
        executionId: payload.execution_id || null,
        timestamp: new Date().toISOString(),
      };

      window.dispatchEvent(new CustomEvent("engagepilot:cart-changed", { detail }));
      window.dispatchEvent(new CustomEvent("engagepilot:state-changed", { detail }));
      this.dispatchEvent(new CustomEvent("engagepilot:cart-changed", {
        detail,
      }));
    }

    async resolveAction(action, decision) {
      const bridgeUrl = normalizeUrl(this.getAttribute("bridge-url"));
      if (!bridgeUrl || parseBoolean(this.getAttribute("demo"), !bridgeUrl)) {
        this.addMessage({ role: "assistant", text: decision === "confirm" ? "Demo confirmation received. Live execution will be enabled when the secure store bridge is connected." : "Action cancelled." });
        return;
      }

      const headers = { "Content-Type": "application/json", "Accept": "application/json" };
      if (this.sessionToken) headers["X-EngagePilot-Customer-Token"] = this.sessionToken;
      const response = await fetch(`${bridgeUrl}/actions/${decision}`, {
        method: "POST",
        credentials: "omit",
        headers,
        body: JSON.stringify({ execution_id: action.executionId || action.execution_id || null, session_id: this.sessionId }),
      });
      if (!response.ok) throw new Error("The action decision could not be processed.");
      this.consumeResponse(await response.json());
    }

    demoResponse(message) {
      const text = message.toLowerCase();
      return new Promise((resolve) => {
        setTimeout(() => {
          if (text.includes("stock")) {
            resolve({ type: "text", route: "tool", capability_key: "inventory.check", text: "Live stock will appear here once this website's secure EngagePilot bridge is connected." });
          } else if (text.includes("order")) {
            resolve({ type: "text", route: "tool", capability_key: "orders.list", text: "Order-aware assistance is ready in the widget UI. Customer identity will be linked through the secure website bridge." });
          } else if (text.includes("return") || text.includes("policy")) {
            resolve({ type: "text", route: "rag", text: "Store policy answers will be grounded in the business Knowledge Base once the live bridge is enabled." });
          } else if (text.includes("cancel") || text.includes("clear")) {
            resolve({ type: "confirmation", route: "tool", capability_key: "store.action", text: "This action needs your confirmation before it runs.", action: { executionId: "demo", summary: "A real action summary will be shown here before execution." } });
          } else {
            resolve({ type: "text", route: "tool", capability_key: "products.search", text: "EngagePilot is ready to search this store's catalog once the secure bridge is connected." });
          }
        }, 650);
      });
    }
  }

  if (!customElements.get("engagepilot-widget")) customElements.define("engagepilot-widget", EngagePilotWidget);

  function installNavigationSignal() {
    if (window.__engagePilotNavigationSignalInstalled) return;
    window.__engagePilotNavigationSignalInstalled = true;
    ["pushState", "replaceState"].forEach((methodName) => {
      const original = window.history[methodName];
      if (typeof original !== "function") return;
      window.history[methodName] = function (...args) {
        const result = original.apply(this, args);
        window.dispatchEvent(new Event("engagepilot:navigation"));
        return result;
      };
    });
  }

  function autoMountFromScript() {
    installNavigationSignal();
    const scripts = Array.from(document.scripts);
    const script = scripts.reverse().find((item) => item.hasAttribute("data-engagepilot") || /engagepilot-widget(?:\.min)?\.js(?:\?|$)/.test(item.src || ""));
    if (!script || script.getAttribute("data-auto-mount") === "false") return;
    if (document.querySelector("engagepilot-widget[data-auto-mounted='true']")) return;

    const mount = () => {
      const widget = document.createElement("engagepilot-widget");
      widget.dataset.autoMounted = "true";
      const mapping = {
        "data-connection-id": "connection-id",
        "data-bridge-url": "bridge-url",
        "data-identity-bridge-url": "identity-bridge-url",
        "data-auth-token-storage-key": "auth-token-storage-key",
        "data-refresh-token-storage-key": "refresh-token-storage-key",
        "data-authenticated-user-storage-key": "authenticated-user-storage-key",
        "data-auth-refresh-url": "auth-refresh-url",
        "data-exclude-paths": "exclude-paths",
        "data-debug": "debug",
        "data-position": "position",
        "data-accent": "accent",
        "data-brand-name": "brand-name",
        "data-customer-name": "customer-name",
        "data-demo": "demo",
      };
      Object.entries(mapping).forEach(([source, target]) => {
        const value = script.getAttribute(source);
        if (value != null) widget.setAttribute(target, value);
      });
      document.body.appendChild(widget);
      window.EngagePilotWidget = {
        version: VERSION,
        element: widget,
        open: () => widget.open(),
        close: () => widget.close(),
        toggle: () => widget.toggle(),
      };
    };

    if (document.body) mount();
    else window.addEventListener("DOMContentLoaded", mount, { once: true });
  }

  autoMountFromScript();
})();

/* Zarposh signature v1 */
;(()=> {
const mark='data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAxMDAgMTAwIj48ZGVmcz48cmFkaWFsR3JhZGllbnQgaWQ9InIiIGN4PSIzNiUiIGN5PSIyNCUiIHI9Ijg0JSI+PHN0b3Agc3RvcC1jb2xvcj0iIzlhMjUzOCIvPjxzdG9wIG9mZnNldD0iMSIgc3RvcC1jb2xvcj0iIzM3MDUxMCIvPjwvcmFkaWFsR3JhZGllbnQ+PGxpbmVhckdyYWRpZW50IGlkPSJnIiB4Mj0iMCIgeTI9IjEiPjxzdG9wIHN0b3AtY29sb3I9IiNmZmYwY2IiLz48c3RvcCBvZmZzZXQ9IjEiIHN0b3AtY29sb3I9IiNlZGI0NTciLz48L2xpbmVhckdyYWRpZW50PjwvZGVmcz48cGF0aCBmaWxsPSJ1cmwoI3IpIiBkPSJNMCAwSDEwMFYxMDBIMFoiLz48Y2lyY2xlIGN4PSI1MCIgY3k9IjUwIiByPSI0NCIgc3Ryb2tlPSIjZWRiZDczIiBzdHJva2Utd2lkdGg9IjEuMiIgZmlsbD0ibm9uZSIvPjxnIGZpbGw9InVybCgjZykiIHRyYW5zZm9ybT0idHJhbnNsYXRlKDEgLTIwNCkgc2NhbGUoLjMzMykiPjxwYXRoIGQ9Ik04MSA3MjhRNzggNjcxIDEzNCA2NzVDMTYwIDY3NiAxOTYgNjg2IDIyOSA2NzVMMTE5IDgxM0MxNTYgODAzIDIwNSA4NDIgMjIyIDc4M1EyMjIgODUzIDE2NSA4NDRDMTI3IDgzNyA4OCA4MjEgNjAgODU2TDE4MiA3MDBDMTU0IDcxMiA5NCA2ODAgODEgNzI4WiIvPjwvZz48cGF0aCBmaWxsPSIjZmZkYThlIiBkPSJNNzMgMjBxMSA5IDkgMTAtOCAxLTkgMTAtMS05LTktMTAgOC0xIDktMTAiLz48L3N2Zz4=',logo='data:image/svg+xml;base64,PHN2ZyB4bWxuczp4bGluaz0iaHR0cDovL3d3dy53My5vcmcvMTk5OS94bGluayIgeG1sbnM9Imh0dHA6Ly93d3cudzMub3JnLzIwMDAvc3ZnIiB2aWV3Qm94PSI1NCA2NTUgMTAxNiAyMjAiIGZpbGw9IiNGRkY3RTgiIGZpbGwtcnVsZT0iZXZlbm9kZCIgcm9sZT0iaW1nIiBhcmlhLWxhYmVsPSJaQVJQT1NIIj4KPHRpdGxlPlpBUlBPU0g8L3RpdGxlPgo8cGF0aCBkPSJNODEgNzI4UTc4IDY3MSAxMzQgNjc1QzE2MCA2NzYgMTk2IDY4NiAyMjkgNjc1TDExOSA4MTNDMTU2IDgwMyAyMDUgODQyIDIyMiA3ODNRMjIyIDg1MyAxNjUgODQ0QzEyNyA4MzcgODggODIxIDYwIDg1NkwxODIgNzAwQzE1NCA3MTIgOTQgNjgwIDgxIDcyOFoiLz4KPHBhdGggZD0iTTIxMyA4MzdDMjMzIDgyNiAyMjYgODA0IDI1MCA3NTFDMjExIDcwMiAyODQgNzAyIDI5MSA2NTlDMjk3IDcwMSAzNzAgNjk2IDMyOSA3NDhDMzUxIDc4MyAzNTEgODIwIDM3MyA4MzZRMzMyIDgzMSAzMDkgODM3QzMyNyA4MjYgMzIyIDc5OSAzMjAgNzc1SDI1NUMyNTAgODAxIDI1MiA4MjkgMjcxIDgzN1EyNDYgODMyIDIxMyA4MzdaTTI1NiA3NjhIMzE5QzMxMCA3MTYgMzI1IDczMiAyOTAgNjkyQzI4NSA3MTIgMjY2IDcwOSAyNjMgNzM4WiIvPgo8cGF0aCBkPSJNMzYxIDY4MEg0MzlDNTExIDY4MCA1MDUgNzU5IDQyMCA3NjdDNDc5IDc2NiA1MDkgODg2IDU3MiA4NTFDNTAzIDkyMCA0NDcgNzg2IDQwNiA3NjhWODA1UTQwNiA4MjUgNDI0IDgzN0wzNjAgODM2UTM3OSA4MjcgMzc5IDgwMlY3MTRRMzc5IDY5MSAzNjEgNjgwWk00MDYgNjg0Vjc2NEM0NjkgNzY0IDQ3MSA2ODQgNDIxIDY4NFoiLz4KPHBhdGggZD0iTTUwMSA2ODBINTc1QzY0MiA2ODAgNjQyIDc2NyA1NzEgNzY3SDU0NVY3OTJRNTQ1IDgyNSA1NzIgODM2UTUzNyA4MzIgNTAyIDgzN1E1MTkgODI1IDUxOSA3OThWNzExUTUxOSA2OTEgNTAxIDY4MFpNNTQ1IDY4NVY3NjJINTYwQzYwMiA3NjIgNjAzIDY4NSA1NTggNjg1WiIvPgo8cGF0aCBkPSJNNzA3IDY3N0M4MTcgNjc3IDgyMiA4NDIgNzA3IDg0MkM1OTIgODQyIDU5NCA2NzcgNzA3IDY3N1pNNzA3IDY4M0M2MjYgNjgzIDYyNiA4MzYgNzA3IDgzNkM3ODcgODM2IDc4NyA2ODMgNzA3IDY4M1oiLz4KPHBhdGggZD0iTTg5NSA2NzlRODk1IDcwNyA4NzkgNzI3Qzg3NSA2OTQgODMyIDY2OCA4MjEgNjk1QzgwNyA3MjcgOTAyIDczOSA5MDIgNzk2QzkwMiA4NDQgODM5IDg2MyA3OTUgODI5UTc4NiA3OTYgODEyIDc3M0M3OTcgODA5IDg0OSA4NTYgODY4IDgyNUM4OTAgNzg5IDc4OSA3NjIgNzk2IDcxNlE4MDEgNjY0IDg2OCA2ODFRODg5IDY4OSA4OTUgNjc5WiIvPgo8cGF0aCBkPSJNOTA1IDY3OFE5MzYgNjg3IDk2NSA2NzlROTQ3IDY5MCA5NDcgNzE4Vjc1MEgxMDE3VjcxNVExMDE3IDY5MCA5OTkgNjgwUTEwMzMgNjg2IDEwNjEgNjc3UTEwNDMgNjkxIDEwNDMgNzE4VjgwMFExMDQzIDgzMCAxMDY0IDg0M1ExMDMxIDgzMCA5OTggODQyUTEwMTcgODMwIDEwMTcgODAwVjc1N0g5NDdWODAxUTk0NyA4MjggOTY4IDg0MlE5MzYgODMxIDkwMiA4NDRROTIwIDgyOSA5MjAgODAwVjcxNlE5MjAgNjkwIDkwNSA2NzhaIi8+CjxnIHRyYW5zZm9ybT0idHJhbnNsYXRlKDcwNyA3NTUpIiBmaWxsPSIjRUJCRTY5Ij4KPGcgaWQ9InBldGFsIj48cGF0aCBkPSJNMCAtNjRDLTYgLTQ3IC0zMSAtMzYgMCAtMTBDMzEgLTM2IDYgLTQ3IDAgLTY0Wk0wIC01MUMtNSAtNDAgLTE3IC0zNCAwIC0xN0MxNyAtMzQgNSAtNDAgMCAtNTFaIi8+PHBhdGggZD0iTTAgLTQ3US04IC0zNSAwIC0xOVE4IC0zNSAwIC00N003IC03UTMwIC0xOCAzMyAtMzVRMzAgLTQ1IDQyIC00NVE0MSAtMzUgMzYgLTM1UTM0IC0xOCA3IC03TTIzIC0yM1ExOSAtMzYgMjYgLTM0UTMwIC0zMiAyMyAtMjNNMjcgLTIwUTM4IC0zMCAzOSAtMjRRNDAgLTE4IDI3IC0yMCIvPjwvZz4KPHVzZSB4bGluazpocmVmPSIjcGV0YWwiIHRyYW5zZm9ybT0icm90YXRlKDkwKSIvPjx1c2UgeGxpbms6aHJlZj0iI3BldGFsIiB0cmFuc2Zvcm09InJvdGF0ZSgxODApIi8+PHVzZSB4bGluazpocmVmPSIjcGV0YWwiIHRyYW5zZm9ybT0icm90YXRlKDI3MCkiLz4KPGNpcmNsZSByPSIxMCIvPjxjaXJjbGUgcj0iNCIgZmlsbD0iI0ZGRjVERiIvPjwvZz48L3N2Zz4K';
const css=`
[data-zp-brand]{display:inline-block!important;vertical-align:middle!important;background:transparent url("${logo}") left center/contain no-repeat!important;width:clamp(104px,30vw,146px)!important;height:33px!important;max-width:100%!important;font-size:0!important;line-height:0!important;color:transparent!important;overflow:hidden!important}
[data-zp-brand] *{visibility:hidden!important}
[data-zp-emblem]{background:#4b0714 url("${mark}") center/100% 100% no-repeat!important;border:1px solid #f5cf87!important;color:transparent!important;box-shadow:0 5px 18px #37030f40!important;isolation:isolate!important}
[data-zp-emblem]::before,[data-zp-emblem]::after{display:none!important}
[data-zp-emblem] :is(svg,img,i),[data-zp-emblem] > :not([class*="badge"]):not([class*="unread"]){opacity:0!important}
[data-zp-emblem="launch"]{border-radius:50%!important;outline-offset:3px!important}
[data-zp-emblem="launch"]:focus-visible{outline:2px solid #eac082!important}
[data-zp-cream]{background:linear-gradient(115deg,#fffbf4,#ffefd6)!important;border-color:#e8c793!important}
[data-zp-close]{color:#ffe5ae!important;background:#510e1d!important;border:1px solid #e7bb6d!important;box-shadow:0 4px 16px #32061540!important}
[data-zp-close] svg{color:inherit!important}
`;
const watched=new WeakSet(),styled=new WeakSet();
const text=e=>(e.textContent||'').trim().replace(/\s+/g,' ');
const key=e=>[e.id,e.getAttribute('class'),e.getAttribute('aria-label'),e.title].join(' ');
const control='button,[role="button"]';
const nodes='div,section,header,button,aside,h1,h2,h3,h4,span,strong,p,b,small,label';
const brand=/^(?:NexaMart|Zarposh)\s*AI$/i, hello=/^How can I help you with (?:NexaMart|Zarposh)\?$/i;
function style(root){
 if(styled.has(root))return;
 const s=document.createElement('style');s.textContent=css.replace(/\[data-zp-/g,":is(#zpSigPriority,*)[data-zp-");
 (root.head||root).appendChild(s);styled.add(root)
}
function paint(box){
 const parts=[box,...box.querySelectorAll(nodes)].filter(e=>e instanceof HTMLElement);
 const exact=re=>parts.find(e=>re.test(text(e))&&!e.closest('form,textarea,[contenteditable=true]'));
 const title=parts.find(e=>brand.test(text(e))&&!e.closest('form,textarea,[contenteditable=true],[class*="message"],[data-role="user"]')),ask=exact(/^Ask Zarposh AI(?:\s*✨)?$/i);
 const known=/engage[-_ ]?pilot|shopping copilot|powered securely by engagepilot/i.test(key(box.host||box)+text(box).slice(0,320));
 if(!title&&!ask&&!known)return;
 style(box.getRootNode());
 const greeting=exact(hello);
 if(greeting&&!/Zarposh/.test(text(greeting))&&!greeting.closest('[class*="user-message"],[data-role="user"]')){
  if(!greeting.childElementCount)greeting.textContent='How can I help you with Zarposh?'
  else for(const el of [greeting,...greeting.querySelectorAll('span,b,strong')])for(const n of el.childNodes)if(n.nodeType===3&&/nexamart/i.test(n.data))n.data=n.data.replace(/nexamart/i,'Zarposh');
 }
 if(title){
  if(!title.childElementCount&&/nexamart/i.test(text(title)))title.textContent='Zarposh AI';
  title.dataset.zpBrand='';title.setAttribute('aria-label','Zarposh AI');
  let row=title;
  for(let i=0;i<6&&row&&row!==box;i++,row=row.parentElement){
   const prev=row.previousElementSibling;
   if(prev&&prev instanceof HTMLElement&&text(prev).length<4&&!prev.matches('input,textarea')){
    const r=prev.getBoundingClientRect();
    if(r.width>=26&&r.width<=100&&r.height>=26&&r.height<=100){prev.dataset.zpEmblem='header';break}
   }
  }
 }
 for(const e of parts){
  if(e===title||e.hasAttribute('data-zp-brand'))continue;
  const id=key(e);
  if(/launcher|chat-toggle|widget-toggle|open chat|open assistant|floating-button|bubble-button/i.test(id)||e.matches(control)){
   const r=e.getBoundingClientRect();
   const launcher=/launcher|chat-toggle|widget-toggle|open chat|open assistant|floating-button|bubble-button/i.test(id);
   const fixed=r.right>innerWidth-120&&r.bottom>innerHeight-112;
   if((launcher||fixed&&!title&&(ask||known))&&r.width>=42&&r.width<=104&&Math.abs(r.width-r.height)<8&&!e.closest('form,header,[class*="composer"],[class*="send"],[class*="input"]')&&!/send|minimize|collapse/i.test(id)){
    const open=!!title||e.getAttribute('aria-expanded')==='true'||/close chat/i.test(id);
    if(open){e.removeAttribute('data-zp-emblem');e.dataset.zpClose=''}
    else {e.removeAttribute('data-zp-close');e.dataset.zpEmblem='launch'}
   }
  }
  if(!title)continue;
  if(/(?:^|[-_ ])(?:avatar|brand-icon|logo-icon|bot-icon)(?:$|[-_ ])/i.test(id)&&!e.querySelector('img')&&!/user|customer/.test(id)&&text(e).length<3)e.dataset.zpEmblem='bot';
  if(/shopping copilot/i.test(text(e))&&text(e).length<190&&/ask\. decide/i.test(text(e))&&!e.querySelector('button,header'))e.dataset.zpCream='';
 }
}
function watch(root){
 if(watched.has(root))return;watched.add(root);
 let frame;
 const scan=()=>{
  frame=0;
  if(root!==document)paint(root);
  else for(const el of document.body.children){
   if(el.id==='root'||el.matches('script,style,link,noscript,svg'))continue;
   if(el.shadowRoot)watch(el.shadowRoot);
   else paint(el);
  }
  for(const host of root.querySelectorAll('[id*="engagepilot" i],[class*="engagepilot" i],engagepilot-widget,[id^="ep-"]')){
   if(host.shadowRoot)watch(host.shadowRoot);
   else if(root===document&&host.closest('#root')&&!host.parentElement.closest('[id*="engagepilot" i],[class*="engagepilot" i]'))paint(host)
  }
 };
 const schedule=()=>{if(!frame)frame=requestAnimationFrame(scan)};
 new MutationObserver(schedule).observe(root===document?document.body:root,{childList:true,subtree:true,characterData:true});
 schedule();setTimeout(schedule,800);setTimeout(schedule,2700);
}
if(document.body)watch(document);else document.addEventListener('DOMContentLoaded',()=>watch(document),{once:true});
})();
