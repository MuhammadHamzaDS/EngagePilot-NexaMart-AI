import React,{useState,useRef,useEffect} from 'react'
import {Link,useLocation} from 'react-router-dom'
import useCart from '../hooks/useCart'
import './Royal.css'

const base='/zp-royal/'
const tryOn="/virtual-try-on"
const edits=[
  ['Lal','Rang','The Festive Collection','#bd140d','#41060e','/products?category=women-eastern-wear'],
  ['Noor','Edit','The Lilac Collection','#9564b3','#331c49','/products?gender=WOMEN'],
  ['Sabz','Rang','The Emerald Collection','#067356','#042a23','/products?gender=WOMEN'],
  ['Shab','Edit','The Midnight Collection','#43577d','#111b35','/products?gender=MEN']
]
const links=[['Women','gender=WOMEN'],['Men','gender=MEN'],['Kids','gender=KIDS'],['Accessories','category=fashion-accessories']]
const paths={
 menu:'M2 6h20M2 12h20M2 18h14',close:'M4 4l16 16M20 4L4 20',
 search:'M18 10a8 8 0 1 1-16 0 8 8 0 1 1 16 0m-2 6 6 6',
 bag:'M4 7h16l1 14H3L4 7m4 2V6a4 4 0 0 1 8 0v3',
 user:'M17 7a5 5 0 1 1-10 0 5 5 0 1 1 10 0M3 22a9 8 0 0 1 18 0',
 star:'M12 1Q13 11 23 12Q13 13 12 23Q11 13 1 12Q11 11 12 1Z',
 right:'M2 12h20m-8-8 8 8-8 8',left:'M22 12H2m8-8-8 8 8 8',arrow:'M5 19 19 5H6m13 0v13'
}
function Icon({name}){return <svg width="22" height="22" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="1.55" strokeLinecap="round" strokeLinejoin="round" fill="none" aria-hidden="true"><path d={paths[name]}/></svg>}
export function RoyalNav({children}){
 const loc=useLocation(),[open,set]=useState(false),btn=useRef()
 const cart=useCart()||{}
 const count=Number(cart.cartCount??cart.totalItems??cart.cart?.item_count??0)
 useEffect(()=>set(false),[loc.key])
 if(loc.pathname!=='/')return children
 return <div className="zr-head" onKeyDown={e=>{if(e.key==='Escape'){set(false);btn.current?.focus()}}}>
  <nav className="zr-nav" aria-label="Featured collections">
   <button ref={btn} type="button" aria-label={open?'Close menu':'Full store menu'} aria-expanded={open} aria-controls="zr-more" onClick={()=>set(!open)}><Icon name={open?'close':'menu'}/></button>
   <Link to="/" className="zr-logo"><img src={base+'brand.svg'} alt="Zarposh"/><span className="zp-motto">Wear the Royalty.</span></Link>
   <div className="zr-links">{links.map(([name,q])=><Link key={q} to={'/products?'+q}>{name}</Link>)}</div>
   <Link className="zr-studio" to="/fashion-studio" aria-label="AI Fashion Studio"><Icon name="star"/><span>AI Fashion Studio</span></Link>
   <Link className="zr-search" to="/products" aria-label="Browse and search products"><Icon name="search"/></Link>
   <Link to="/account" aria-label="My account"><Icon name="user"/></Link>
   <Link to="/cart" aria-label={'Shopping cart, '+count+' items'}><Icon name="bag"/>{count>0&&<sup>{count}</sup>}</Link>
  </nav>
  <div id="zr-more" hidden={!open}>{open&&children}</div>
 </div>
}
export default function RoyalHero(){
 const [i,set]=useState(0),area=useRef(),start=useRef()
 const [a,b,caption,light,shade,target]=edits[i]
 function step(n){set(x=>(x+n+edits.length)%edits.length)}
 useEffect(()=>{
   const el=area.current
   const motion=window.matchMedia('(prefers-reduced-motion: reduce)')
   let frame=0,dx=0,dy=0
   const paint=()=>{
     frame=0
     const box=el.getBoundingClientRect()
     const offset=motion.matches?0:Math.max(0,Math.min(44,-box.top*.09))
     el.style.setProperty('--zr-x',(motion.matches?0:dx)+'px')
     el.style.setProperty('--zr-y',(motion.matches?0:dy+offset)+'px')
   }
   const draw=()=>{if(!frame)frame=requestAnimationFrame(paint)}
   function move(e){if(e.pointerType!=='mouse')return
     const r=el.getBoundingClientRect()
     dx=(e.clientX-r.left-r.width/2)/r.width*24
     dy=(e.clientY-r.top-r.height/2)/r.height*12
     draw()}
   function reset(){dx=dy=0;draw()}
   el.addEventListener('pointermove',move)
   el.addEventListener('pointerleave',reset)
   window.addEventListener('scroll',draw,{passive:true})
   motion.addEventListener('change',reset)
   return ()=>{el.removeEventListener('pointermove',move);el.removeEventListener('pointerleave',reset);window.removeEventListener('scroll',draw);motion.removeEventListener('change',reset);cancelAnimationFrame(frame)}
 },[])
 return <section ref={area} className="zr" aria-label="Zarposh collections" aria-roledescription="carousel"
  style={{'--zr-light':light,'--zr-shade':shade}}
  onTouchStart={e=>{start.current=e.touches.length===1?e.touches[0]:null}}
  onTouchEnd={e=>{if(!start.current)return
   const d=e.changedTouches[0].clientX-start.current.clientX
   if(Math.abs(d)>55&&Math.abs(d)>Math.abs(e.changedTouches[0].clientY-start.current.clientY)*1.6)step(d<0?1:-1)
   start.current=null}}
  onKeyDown={e=>{if(e.key==='ArrowRight')step(1);if(e.key==='ArrowLeft')step(-1)}}>
  <div className="zr-stage">
    <div className="zr-copy" aria-live="polite" aria-atomic="true">
     <p>{caption}</p>
     <h1 key={i}><span>{a}</span> <span>{b}</span></h1>
    </div>
    <div className="zr-portrait">{edits.map((edit,j)=><img alt="" key={edit[2]} className={i===j?'zr-current':''} src={base+j+'.webp'} decoding="async"/>)}</div>
    <div className="zr-actions">
     <Link to={target}>Explore Collection <Icon name="arrow"/></Link>
     <Link to={tryOn}><Icon name="star"/> Virtual Try-On</Link>
    </div>
    <div className="zr-controls">
     <button type="button" aria-label="Previous collection" onClick={()=>step(-1)}><Icon name="left"/></button>
     {edits.map((e,j)=><button type="button" key={j} aria-label={e[0]+' '+e[1]} aria-pressed={i===j} onClick={()=>set(j)}><i/></button>)}
     <button type="button" aria-label="Next collection" onClick={()=>step(1)}><Icon name="right"/></button>
    </div>
  </div>
  <div className="zr-gallery">{links.map(([name,q],j)=><Link to={'/products?'+q} key={q}>
   <img src={base+'card'+j+'.webp'} alt=""/><span><em>0{j+1}</em>{name}</span>
  </Link>)}</div>
 </section>
}

import './tone.js';
