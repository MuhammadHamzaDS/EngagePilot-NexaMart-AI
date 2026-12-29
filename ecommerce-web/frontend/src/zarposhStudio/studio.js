import "./studio.css";

const textOf = e => e.textContent.trim().replace(/\s+/g,' ');
const art = [/complete my look|outfit styl|occasion/i,/budget/i,/fabric|material/i,/wardrobe|closet/i,/try.on|fitting/i,/colou?r|palette/i,/size|measurement/i,/profile|personal/i,/accessor|wish|save/i];
const categories = ['Outfit styling','Smart shopping','Material guide','Your wardrobe','Virtual fitting','Colour guide','Fit guide','Personal style','Accessories'];
function paint(){
 if(!/\/fashion-studio\/?$/i.test(location.pathname))return;
 const headings=[...document.querySelectorAll('#root :is(h1,h2,h3,h4,h5,[role="heading"])')].filter(h=>!h.closest('nav,footer,[role="dialog"]'));
 const anchor=headings.find(h=>/^(complete my look|budget stylist|fabric intelligence)$/i.test(textOf(h)));
 if(!anchor)return;
 let grid=anchor.parentElement;
 while(grid&&grid.id!=='root'){
  const count=[...grid.children].filter(c=>headings.some(h=>c.contains(h)&&/^(complete my look|budget stylist|fabric intelligence)$/i.test(textOf(h)))).length;
  if(count>=2)break;
  grid=grid.parentElement;
 }
 if(!grid||grid.id==='root')return;
 grid.dataset.zsGrid='';
 const title=headings.find(h=>h.tagName==='H1'&&!grid.contains(h));
 if(title){
  title.dataset.zsTitle='';
  const p=title.nextElementSibling;
  if(p?.tagName==='P')p.dataset.zsIntro='';
  let section=grid.parentElement;
  while(section&&section.id!=='root'&&!section.contains(title))section=section.parentElement;
  if(section&&section.id!=='root'&&!section.querySelector('nav,footer'))section.dataset.zsPage='';
 }
 for(const [i,card] of [...grid.children].entries()){
  const h=headings.find(t=>card.contains(t)&&art.some(re=>re.test(textOf(t))))||headings.find(t=>card.contains(t));
  if(!h)continue;
  const id=art.findIndex(re=>re.test(textOf(h)));
  const n=id<0?3+i%6:id;
  card.dataset.zsCard=String(n);
  card.style.setProperty('--zs-art','url("/zp-royal/studio/'+n+'.webp")');
  h.dataset.zsName='';
  const leaves=[...card.querySelectorAll('span,div,p,small,a,button,strong,b')].filter(el=>!el.querySelector('h1,h2,h3,h4,h5,p,span,a,button,div,strong,b')&&el!==h&&!h.contains(el));
  card.querySelectorAll('[data-zs-action]').forEach(el=>el.removeAttribute('data-zs-action'));
  card.removeAttribute('data-zs-go');
  card.removeAttribute('data-zs-pending');
  const studioActions=[...card.querySelectorAll('a,button,[role="button"],span,div,strong,b,small,footer')].filter(el=>
    !el.closest('p,h1,h2,h3,h4,h5,h6')&&
    !!(h.compareDocumentPosition(el)&4)&&
    /^(?:open studio|view studio|explore|launch|start|try now)\s*[\u2192\u2197\u203a>]?$/i.test(textOf(el)));
  const action=studioActions.find(el=>el.matches('a,button,[role="button"]'))||
    studioActions.find(el=>el.querySelector('svg'))||studioActions.at(-1);
  const soon=leaves.find(el=>/^coming soon$/i.test(textOf(el)));
  const linked=card.matches('a[href],button:not(:disabled)')||!!card.querySelector('a[href],button:not(:disabled)');
  const status=leaves.find(el=>/^available$/i.test(textOf(el)));
  const label=leaves.find(el=>el!==action&&el!==soon&&el!==status&&el.tagName!=='P'&&textOf(el).length>1&&textOf(el).length<34&&!!(el.compareDocumentPosition(h)&4));
  if(label)label.dataset.zsLabel='';
  else h.dataset.zsKicker=categories[n];
  if(status&&(action||linked))status.dataset.zsHide='';
  if(action)action.dataset.zsAction='';
  
  else if(soon){soon.dataset.zsHide='';card.dataset.zsPending=''}
  else if(linked)card.dataset.zsGo='';
  for(const icon of card.querySelectorAll('svg')){
   if(action?.contains(icon)||icon.closest('button,a')&&icon.closest('button,a')!==card)continue;
   if(icon.compareDocumentPosition(h)&4){
    let box=icon;
    while(box.parentElement!==card&&!textOf(box.parentElement)&&!box.parentElement.querySelector('a,button'))box=box.parentElement;
    box.setAttribute('data-zs-hide','');
   }
  }
  for(const child of card.children){
   if(child.contains(h)||child.matches('a,button')||child.querySelector('a,button'))continue;
   if(child.querySelector('[data-zs-hide]')&&/^(available|coming soon)?$/i.test(textOf(child)))child.dataset.zsHide='';
  }
 }
}
const root=document.getElementById('root');
if(root){
 let frame;
 const update=()=>{cancelAnimationFrame(frame);frame=requestAnimationFrame(paint)};
 const observer=new MutationObserver(update);
 observer.observe(root,{childList:true,subtree:true,characterData:true});
 update();
 if(import.meta.hot)import.meta.hot.dispose(()=>{observer.disconnect();cancelAnimationFrame(frame)});
}
