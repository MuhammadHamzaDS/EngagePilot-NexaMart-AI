import './tone.css';
function collections(el){
 if(!(el instanceof Element))return;
 const selector='a[href*="products"],[data-z-collection]';
 const links=new Set(el.querySelectorAll(selector));
 links.add(el.closest(selector));
 for(const link of links){
  if(!link||link.closest('.zr,.product-card')||!link.querySelector('img'))continue;
  if(!/explore collection|(?:women|men|kids)[’']?s? collection/i.test(link.textContent))continue;
  link.dataset.zCollection='';
  for(const node of link.querySelectorAll('a,span,small,div')){
   if(!node.querySelector('div,span,img,h2,h3,p')&&/^explore collection/i.test(node.textContent.trim()))node.dataset.zpExplore='';
  }
 }
}
const app=document.getElementById('root');
if(app){
 collections(app);
 const observer=new MutationObserver(records=>{for(const r of records)r.addedNodes.forEach(collections)});
 observer.observe(app,{subtree:true,childList:true});
 if(import.meta.hot)import.meta.hot.dispose(()=>observer.disconnect());
}
