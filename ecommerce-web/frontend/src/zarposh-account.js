// Zarposh storefront title and account menu clearance
function brand() {
  const title = document.title.replace(/\bnexamart\b/gi, 'Zarposh')
  if (document.title !== title) document.title = title
}
brand()
const headWatcher = new MutationObserver(brand)
headWatcher.observe(document.head, { subtree:true, childList:true, characterData:true })

// Account menu takes precedence over the floating support launcher.
const hidden = new Set()
function syncMenu() {
  const candidates = document.querySelectorAll('button, a, [role="menuitem"], [role="button"], [data-zp-exit]')
  let menu = null
  for (const exit of candidates) {
    if (![exit.textContent,exit.title,exit.getAttribute('aria-label')].some(t => /^(?:sign|log)\s*out$/i.test((t||'').trim()))) continue
    if (!exit.getClientRects().length || getComputedStyle(exit).visibility !== 'visible') continue
    for(let p=exit.parentElement;p && p!==document.body && p.id!=='root';p=p.parentElement){
      const r=p.getBoundingClientRect()
      if (p.getAttribute('aria-hidden')==='true' || !r.width || !r.height || r.right<=0 || r.left>=innerWidth || r.bottom<=0 || r.top>=innerHeight) continue
      const css=getComputedStyle(p)
      if(css.opacity==='0'||css.visibility!=='visible') continue
      if ((/My Account|Security Center|Email Preferences|Support Tickets/i.test(p.textContent) ||
          /dropdown|account-menu|profile-menu|user-menu/i.test(p.className)) &&
          (['absolute','fixed'].includes(css.position) || ['auto','scroll'].includes(css.overflowY) || p.getAttribute('role')==='menu')){
        menu=p
        break
      }
    }
    if(menu)break
  }
  if (!menu) {
    for (const [el,value,priority] of hidden) {
      if (value) el.style.setProperty('display',value,priority)
      else el.style.removeProperty('display')
    }
    hidden.clear()
    return
  }
  function hide(el) {
    if(!el || el===document.body || el.id==='root' || el.contains(menu) || menu.contains(el) || el.style.display==='none')return
    hidden.add([el,el.style.getPropertyValue('display'),el.style.getPropertyPriority('display')])
    el.style.setProperty('display','none','important')
  }
  const root=document.getElementById('root')
  const elements = new Set(document.querySelectorAll('body > :not(script),iframe,[id*="engagepilot" i],[class*="engagepilot" i],[id*="chat-widget" i],[class*="chat-widget" i]'))
  for (const x of [30,55,80,120,170]) {
    for (const y of [35,60,85]) {
      for(const node of document.elementsFromPoint(innerWidth-x,innerHeight-y)) elements.add(node)
    }
  }
  for(const el of elements) {
    if(el===document.body || el===document.documentElement || el.contains(menu)||menu.contains(el) || !el.getClientRects().length)continue
    const outside=!root?.contains(el)
    const mark=[el.id,el.className,el.getAttribute('src'),el.title,el.getAttribute('aria-label')].join(' ')
    const branded=/engage[-_ ]?pilot|chat[-_ ]?(bot|widget|launcher)|support[-_ ]?widget/i.test(mark) ||
      /ask engagepilot/i.test(el.textContent.slice(0,180))
    const box=el.getBoundingClientRect()
    const corner=box.right>innerWidth-230 && box.bottom>innerHeight-150
    if(!branded && !(outside && corner && (el.tagName==='IFRAME' || el.shadowRoot || (el.matches('div:empty') && box.right>innerWidth-95) || (box.width<=110 && box.height<=110 && box.right>innerWidth-95))))continue
    let layer=el
    while(layer && layer!==document.body && layer!==root && !layer.contains(menu)) {
      if(getComputedStyle(layer).position==='fixed'){
        const rect=layer.getBoundingClientRect()
        if(branded || (outside && corner && rect.width<=550 && rect.height<=210)) hide(layer)
        break
      }
      layer=layer.parentElement
    }
    if(branded && outside && (el.tagName==='IFRAME' || el.shadowRoot || (el.parentElement===document.body && !el.matches('script,style,link')))) hide(el)
    else if(outside && corner && (el.tagName==='IFRAME'||el.shadowRoot) && box.width<=550 && box.height<=210) hide(el)
  }
}
let frame=0
function schedule(){
  if(!frame) frame=requestAnimationFrame(()=>{frame=0;syncMenu()})
}
new MutationObserver(schedule).observe(document.body,{childList:true,subtree:true,attributes:true,attributeFilter:['class','hidden','aria-hidden','aria-expanded','style']})
for (const event of ['resize','transitionend','animationend','click','keydown']) window.addEventListener(event,schedule,true)
schedule()
