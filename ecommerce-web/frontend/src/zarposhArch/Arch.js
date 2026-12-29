import "./Arch.css";
const images={
  "/media/products/39/27e254694dc14ea881fa77cbca22f128.webp": "/zp-royal/cut-ff4e368a9c2bf333d56b64d2.webp",
  "/media/products/38/0fca0078f39743caabb79beffef399cd.webp": "/zp-royal/cut-7338ae6809949fd31edc18db.webp",
  "/media/products/37/2bcdb9b98c224afa8ce1e703da8c40fe.webp": "/zp-royal/cut-da20b9fe80a3f9bd16d8f1ba.webp",
  "/media/categories/shoes-footwear/pGicrvtvUwERNMfx-QVoHIVOc5boO2S2yDbBuRuuVXVx69hkHlenI-BdClLkPI6hRlDxL4QLkvhrY2SAXw8xE9rJtKm3KemNN4qM4bXN9aaUwAXLd-Nl920MmneqlzGJS8kQTfTG0Cy26vO9DmW89LjsFiyfvlwI7grWmxqRRp4.jpg": "/zp-royal/cut-b3ae333a9ab9600048b40d99.webp",
  "/media/products/36/66367ed02dbc4389ac01d0f1172657ee.webp": "/zp-royal/cut-bbe3df6a556d485dfc9b2514.webp",
  "/media/products/35/9f88c8359b9f45f4b8ce892ac3fe2192.webp": "/zp-royal/cut-4778805138e7b23420087f41.webp",
  "/media/products/34/5141bd8729b84586b18ab8067acdbf79.webp": "/zp-royal/cut-13ff5af5daf986ba5d14129c.webp",
  "/media/products/33/9890124bd3da41b0a2b864140ba7045f.webp": "/zp-royal/cut-569f447870483d2be98c746e.webp",
  "/media/products/32/5f8522142542409a9a97feda4c2a7426.webp": "/zp-royal/cut-19d77febdb1347eae0dcf8c7.webp",
  "/media/products/31/21b8f047ce824cdca5432b14a03bafac.webp": "/zp-royal/cut-fad605ddf62a2556f7faae31.webp",
  "/media/products/30/799e9240fcd3414ca04be750e8de3fcf.webp": "/zp-royal/cut-8178fbffd5de0cfe40638029.webp",
  "/media/products/29/301c67eead734c2192f858ed4fd6d401.webp": "/zp-royal/cut-90c66156373890ca9a197c58.webp",
  "/media/products/28/4b03eb9dcec24254be56e3f25f84e5f5.webp": "/zp-royal/cut-0e7c59b5820161b898a2b210.webp",
  "/media/products/27/c73b38b8ce9343fdb421fd866d32230d.webp": "/zp-royal/cut-7940b2004f398a4f8794563e.webp",
  "/media/products/26/36c0e5ebeaf24ad59247f5fe59635f53.webp": "/zp-royal/cut-92f3b7cfc6ce0e22c9c6c1ab.webp",
  "/media/products/25/dbb6d77d2bad4e8ab879de4fd6d750f0.webp": "/zp-royal/cut-423f6f9b700bfe30a80a1555.webp",
  "/media/products/24/d43ec24ea7414588a3fd72f5c74b5ab1.webp": "/zp-royal/cut-951b1fee0396a5c7e685c8ef.webp",
  "/media/products/23/51f575ca64b2400297e111e29d9777c0.webp": "/zp-royal/cut-e62a393760a6ddd9a9c565b8.webp",
  "/media/products/22/95846240745248e0b509ee86913d973d.webp": "/zp-royal/cut-35bd02a2b138f1639bf78d6b.webp",
  "/media/products/21/179d9842baa343e39d6ced46eebb2de6.png": "/zp-royal/cut-e8da417fd84d1b5267a34856.webp",
  "/media/products/20/b1341d1c0f5a4bf3b1515fd6ed595e89.webp": "/zp-royal/cut-ded1f33639ea46b09af5b11f.webp",
  "/media/products/19/a739012de9524b0f8eca0c2b1690a075.png": "/zp-royal/cut-473a186837f9e76814addd44.webp",
  "/media/products/18/0beab1f7eb56458487ecf2b9e2b3c4a4.webp": "/zp-royal/cut-40891f2232ffc937b4d3e678.webp",
  "/media/products/17/52ad4cddc5594c27bed922d1d0f3e0b6.jpg": "/zp-royal/cut-b3ae333a9ab9600048b40d99.webp",
  "/media/products/16/bc0ed17cfb214d0b98a1c9d62df530ae.jpg": "/zp-royal/cut-d0be831ad110ed452b276ea0.webp",
  "/media/products/15/ee8aa8d4700747f08516a8ec48367203.jpg": "/zp-royal/cut-1875cc7aafcee587f7488575.webp",
  "/media/categories/sports-fitness/LEoJ-ODCLbZ7IdPHQTv3couyvdZpjEjw9BKdUroJL0_ZeCj56eaUGNbnXS0cNas-GsE0CW6HuJZcGGFYeJiTamDlqoakUrdEAB4C5TBzOj20tsMKQdNYbBFQ6-iQKTHTmoaYRHhc2ntRFo4Ek8uKl_lQkSNX85cxp4qjQzwaif8.jpg": "/zp-royal/cut-b0acc4008390c3115560b74a.webp",
  "/media/products/14/f7fac4edb707400598f33e1355d5996b.jpg": "/zp-royal/cut-3036fbf554b548feafeb980f.webp",
  "/media/products/13/70aa3b1f1ea0466c90be6129c3337d3b.jpg": "/zp-royal/cut-b0acc4008390c3115560b74a.webp",
  "/media/products/12/d1d75402791c4e068489c52dac0d305c.jpg": "/zp-royal/cut-97d834dea197855f27356ec1.webp",
  "/media/categories/beauty-personal-care/j9gY-f2n0OCC0r9-6F9_WJ9r2DUJveBCfzu7e1ApcJYn3vs-x1VcZ2yhzu7ZRmT_metlzE_4JeAV95CQgfZ2aHFZWEYCueK115iMMxJTABXqwpkk0kA34k7KScZlVxrroyLiaQrC-_wvbVFR-4l0Eu4AhZtSf6KKUUxNzvie6mVYapmvugWWhhFA95bCBn--.jpg": "/zp-royal/cut-97d834dea197855f27356ec1.webp",
  "/media/products/11/e055756e2aa54660adbda2915bb6f4cb.jpg": "/zp-royal/cut-150978b795b558273cb6caa3.webp",
  "/media/products/10/4e30e568c058428eae0f5211105341e4.jpg": "/zp-royal/cut-eebba78d2660a77118135d28.webp",
  "/media/products/9/1851eda33a514339b90e34131c35a2e3.jpg": "/zp-royal/cut-07f517a22b9ac310a9e6a4f8.webp",
  "/media/categories/home-kitchen/a3c8OQpfXnp0vSq7NyFHcuOR5FNgs2rWqMyz2f0BA3yPOR58PPir4s9Ak27WNJfCTrOrP1vo9ZhQqpb8AkueagsM8s1EgQSpD2IbJuA5w1LDcBUJVz9xOdjhqNE9rBXecF2vpS0ZUXok0J5vxZZpdPwy0nSjF3aluUs-2HAkrlM.jpg": "/zp-royal/cut-f8c1104b37dab6f00596908e.webp",
  "/media/products/8/4011e7cb5f1a41809a27347fd5e21594.jpg": "/zp-royal/cut-87eb5caffc29b103387fd969.webp",
  "/media/products/7/4a15ce22166842d4a50c5bb850eff0d2.jpg": "/zp-royal/cut-f543b063c31e055ccc47b117.webp",
  "/media/products/6/61353fe3dd5b424db2028f692f91739e.jpg": "/zp-royal/cut-9d4103a2d9d1c567e5e6e6bf.webp",
  "/media/categories/fashion-clothing/Cu6lYH20sMgM06SiqxZoFlLcsVNnyEBIGqSsdX1lECjAhTxLXYCMOzNK2TiCvTFeMLHJuDMnzCdf9vnvWoaaV0YibNKmYJMQi9Gqt4R7bCbglvSKXqcgKEtjbYfh4qzFGwZzPOWVKCOVHQBb06S1GZf9f7JRGvwixsDmCOCuMQE.jpg": "/zp-royal/cut-9d4103a2d9d1c567e5e6e6bf.webp",
  "/media/products/5/c3bec5e1a2424edba8673ce79dea33ea.jpg": "/zp-royal/cut-19ed3c30513a18c28bca9180.webp",
  "/media/products/4/32af47d743f5469e9a3faef0b848b5e1.jpg": "/zp-royal/cut-0b52d9eeb47df38fdacc8d12.webp",
  "/media/products/3/aec0bd75f2ea443187df4aaea724f1b7.jpg": "/zp-royal/cut-b6d3886042c1dc21a0cf1f85.webp",
  "/media/categories/electronics/W4A9o_tyf9yLVhfDOu6L3JZoSKZVg2-wf_-DQ8WIS2ce_a2tTc2EtxjX1c4WMwHPnWsIxTLS9L5WtQ_OSGL6fIOlqooyTD_VjLogAZSGwjmsGTSdcPH0MTXN3J8QYzhCLMYrUHmUWQ_ueIpS3O0FxssAN7vaC7Jbm9SQ9ZOZ3gHwIFPXQK1vTzIB8pc_WttK.jpg": "/zp-royal/cut-b6d3886042c1dc21a0cf1f85.webp",
  "/media/products/2/3f7dcf0f6e8c4e02aae7b879bd2aed01.jpg": "/zp-royal/cut-83b98a39f3391a4d69390d2b.webp",
  "/media/products/1/facedb6976904bc7a80d037fd74404d3.png": "/zp-royal/cut-14a4deb9a3e6be620dd38838.webp",
  "/fashion/collections/kids.png": "/zp-royal/cut-4f6e1ba3ccf0676bc0f18bd5.webp",
  "/fashion/collections/men.png": "/zp-royal/cut-473a186837f9e76814addd44.webp",
  "/fashion/collections/women.png": "/zp-royal/cut-e8da417fd84d1b5267a34856.webp"
};
function find(src){
 if(!src||/^(data:|blob:)/i.test(src))return;
 try{
  const path=decodeURIComponent(new URL(src,document.baseURI).pathname);
  return images[path]||images[path.substring(path.indexOf('/media/'))];
 }catch{return}
}
function apply(el){
 if(!(el instanceof HTMLElement)||!el.closest('#root')||el.closest('.zr,.zr-portrait,[data-original-photo]'))return;
 const img=el.tagName==='IMG';
 const raw=img?el.src:el.style.backgroundImage;
 const url=img?find(raw)||((el.srcset||el.parentElement?.tagName==='PICTURE')&&find(el.currentSrc)):find(raw?.match(/url\(["']?([^"')]+)/)?.[1]);
 const attr=img?'data-z-cut':'data-z-bg';
 if(!url){
  if(el.hasAttribute(attr)){el.removeAttribute(attr);el.style.removeProperty('--z-source')}
  return;
 }
 if(el.getAttribute(attr)!==url){
  el.setAttribute(attr,url);
  el.style.setProperty('--z-source','url("'+url+'")');
 }
 const card=el.closest('a,article,button,[class*="collection-card"],[class*="category-card"]');
 if(card&&!card.closest('.product-card,.premium-product-gallery')&&
   (card.matches('.category-card,[class*="collection-card"],[class*="category-card"]')||
    /shop\s+collection/i.test(card.textContent)||card.closest('.categories-section,[class*="collections-grid"]'))){
   card.setAttribute('data-z-collection','');
 }
}
function scan(el){
 if(!(el instanceof HTMLElement))return;
 apply(el);el.querySelectorAll('img,[style*="background"]').forEach(apply);
}
const root=document.getElementById('root');
if(root){
 scan(root);
 new MutationObserver(records=>{
  for(const r of records)if(r.type==='childList')r.addedNodes.forEach(scan);else apply(r.target);
 }).observe(root,{subtree:true,childList:true,attributes:true,attributeFilter:['src','srcset','style']});
 root.addEventListener('load',e=>apply(e.target),true);
}
