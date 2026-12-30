// Zarposh • product motion. Observe navigation without intercepting React links.
const main = '.premium-product-main-image > img';
const cards = '.product-card,.recent-product-card,.premium-related-card';
const picture = '.product-image-link img,.recent-product-card__image img,.premium-related-card img';
const still = matchMedia('(prefers-reduced-motion: reduce)');
const controller = new AbortController();
function listen(event, fn) {
  window.addEventListener(event, fn, {capture:true, passive:true, signal:controller.signal});
}
let stop = () => {}, last, drag;
function bounds(img) {
  const r=img.getBoundingClientRect(), s=getComputedStyle(img);
  const [l,t,b,a]=['Left','Top','Bottom','Right'].map(k=>parseFloat(s['padding'+k])||0);
  return {x:r.left+l,y:r.top+t,w:r.width-l-a,h:r.height-t-b};
}
function reveal(img, link, back) {
  stop();
  if(still.matches || !img || !img.animate || !img.complete || !img.naturalWidth) return;
  const start=bounds(img);
  if(start.w<10 || start.y>=innerHeight || start.y+start.h<=0)return;
  const dest=back?link.origin:link.url;
  const ghost=new Image();
  ghost.alt='';ghost.setAttribute('aria-hidden','true');ghost.dataset.zpFlight='';
  ghost.src=img.dataset.zCut||img.currentSrc||img.src;
  ghost.style.cssText='position:fixed;left:0;top:0;pointer-events:none;z-index:2147483000;max-width:none;max-height:none;object-fit:contain;filter:drop-shadow(0 19px 18px #1b010975);transform-origin:center;will-change:transform;visibility:hidden;';
  const transform=(box,scale=1,tilt=0,roll=0)=>'translate3d('+box.x+'px,'+box.y+'px,0) perspective(1100px) rotateY('+tilt+'deg) rotateZ('+roll+'deg) scale('+scale+')';
  function setBox(r){ghost.style.width=r.w+'px';ghost.style.height=r.h+'px';ghost.style.transform=transform(r)}
  setBox(start);
  document.body.append(ghost);
  let frame,hidden,old,priority,started=false,timeout,ended=false;
  const begin=performance.now();
  function clean(){
    if(ended)return;
    ended=true;cancelAnimationFrame(frame);clearTimeout(timeout);ghost.remove();
    if(hidden)hidden.style.setProperty('visibility',old,priority);
    if(stop===clean)stop=()=>{};
  }
  stop=clean;
  timeout=setTimeout(clean,2300);
  ghost.onerror=clean;
  const findCard=()=>{
    const matching=Array.from(document.querySelectorAll(cards)).filter(c=>Array.from(c.querySelectorAll('a[href]')).some(a=>a.href===link.url));
    return (matching[link.ordinal]||matching[0])?.querySelector(picture);
  };
  let prior,stable=0,scrolled=false;
  function tick(){
    if(ended)return;
    const elapsed=performance.now()-begin;
    if(location.href!==dest){
      if(elapsed<170&&location.href===(back?link.url:link.origin)){frame=requestAnimationFrame(tick);return}
      return clean();
    }
    if(elapsed>1350||still.matches)return clean();
    frame=requestAnimationFrame(tick);
    if(!ghost.complete||!ghost.naturalWidth)return;
    if(!started){
      started=true;ghost.style.visibility='visible';
      ghost.animate([{transform:transform(start)},{transform:transform({...start,y:start.y-24},1.13,back?15:-15,-4)}],{duration:245,easing:'ease-out',fill:'forwards'});
    }
    const target=back?findCard():document.querySelector(main);
    if(!target||target===img||!target.isConnected)return;
    if(back&&!scrolled){
      scrolled=true;window.scrollTo({top:link.scroll,behavior:'instant'});
      const box=bounds(target);
      if(box.y>innerHeight-40||box.y+box.h<40)target.scrollIntoView({block:'center',behavior:'instant'});
      return;
    }
    if(!hidden){
      hidden=target;old=target.style.getPropertyValue('visibility');priority=target.style.getPropertyPriority('visibility');
      target.style.setProperty('visibility','hidden','important');
    }
    if(target!==hidden)return clean();
    if(!target.complete||!target.naturalWidth)return;
    const end=bounds(target);
    if(end.w<8||end.h<8)return;
    if(prior&&Math.abs(prior.y-end.y)+Math.abs(prior.x-end.x)<2)stable++;else stable=0;
    prior=end;
    if(stable<2||elapsed<210)return;
    if(end.y>innerHeight||end.y+end.h<0)return clean();
    cancelAnimationFrame(frame);
    const from=getComputedStyle(ghost).transform;
    ghost.getAnimations().forEach(a=>a.cancel());
    const mid={x:(start.x+end.x)/2,y:(start.y+end.y)/2-38};
    const sign=back?-1:1;
    const different=new URL(target.dataset.zCut||target.currentSrc||target.src,location.href).href!==ghost.src;
    if(different){hidden.style.setProperty('visibility',old,priority);hidden=null;target.animate([{opacity:0},{opacity:1}],{delay:315,duration:195,fill:'backwards'})}
    const motion=ghost.animate([{transform:from,width:start.w+'px',height:start.h+'px'},
      {transform:transform(mid,1.14,sign*29,sign*5),offset:.46,width:(start.w+end.w)/2+'px',height:(start.h+end.h)/2+'px',opacity:1},
      {transform:transform(end),width:end.w+'px',height:end.h+'px',opacity:different?0:1}],{duration:520,easing:'cubic-bezier(.22,.64,.28,1)',fill:'forwards'});
    if(!back)document.querySelector('.premium-product-summary')?.animate([{opacity:0,transform:'translateY(18px)'},{opacity:1,transform:'none'}],{duration:380,delay:90,fill:'backwards'});
    motion.onfinish=clean;
  }
  frame=requestAnimationFrame(tick);
}
listen('click',e=>{
  if(e.button||e.metaKey||e.ctrlKey||e.shiftKey||e.altKey||e.defaultPrevented)return;
  const a=e.target.closest?.('a[href]');
  if(!a||a.target==='_blank'||a.origin!==location.origin||a.hasAttribute('download'))return;
  stop();
  if(last&&location.href===last.url&&a.href===last.origin){
    reveal(document.querySelector(main),last,true);return;
  }
  const card=a.closest(cards);
  if(!card||!/^\/products\/[^/]+\/?$/.test(a.pathname)||location.href===a.href)return;
  const ordinal=Array.from(document.querySelectorAll(cards)).filter(c=>Array.from(c.querySelectorAll('a[href]')).some(l=>l.href===a.href)).indexOf(card);
  last={ordinal,origin:location.href,url:a.href,scroll:scrollY,key:history.state?.key};
  reveal(card.querySelector(picture),last,false);
});
listen('popstate',e=>{
  stop();
  if(last&&location.href===last.origin&&last.key===e.state?.key)reveal(document.querySelector(main),last,true);
  else if(last&&location.href===last.url){
    const a=Array.from(document.links).find(a=>a.href===last.url&&a.closest(cards));
    reveal(a?.closest(cards)?.querySelector(picture),last,false);
  }
});
for(const type of ['pagehide','wheel','touchmove','resize'])listen(type,()=>stop());
listen('pointerdown',e=>{
  drag=null;
  const el=e.target.closest?.('.premium-product-main-image');
  if(el&&e.isPrimary&&!e.button)drag={el,id:e.pointerId,x:e.clientX,y:e.clientY};
});
listen('pointercancel',()=>drag=null);
listen('pointerup',e=>{
  if(!drag||e.pointerId!==drag.id)return;
  const {el,x,y}=drag;drag=null;
  const dx=e.clientX-x;
  if(!el.isConnected)return;
  if(Math.abs(dx)<6&&Math.abs(e.clientY-y)<6&&el.contains(e.target)){
    if(!still.matches)el.querySelector('img')?.animate([{transform:'none'},{transform:'perspective(950px) translateY(-10px) rotateY(-21deg) scale(1.09)'},{transform:'perspective(950px) rotateY(14deg) scale(1.06)'},{transform:'none'}],{duration:740});
    return;
  }
  if(Math.abs(dx)<40||Math.abs(dx)<1.6*Math.abs(e.clientY-y))return;
  const thumbs=[...el.closest('.premium-product-gallery').querySelectorAll('.premium-product-thumbnails button')];
  if(thumbs.length>1){
    const i=Math.max(0,thumbs.findIndex(b=>b.classList.contains('active')));
    thumbs[(i+(dx<0?1:-1)+thumbs.length)%thumbs.length].click();
  }
  if(!still.matches)el.querySelector('img')?.animate([{transform:'none'},{transform:'perspective(900px) rotateY('+Math.sign(dx)*23+'deg) scale(1.06)'},{transform:'none'}],{duration:440});
});
const style=document.createElement('style');
style.textContent='.premium-product-main-image{touch-action:pan-y pinch-zoom}.premium-product-main-image>img{-webkit-user-drag:none;user-select:none}';
document.head.append(style);
if(import.meta.hot)import.meta.hot.dispose(()=>{stop();style.remove();controller.abort()});
