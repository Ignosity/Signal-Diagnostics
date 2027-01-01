import React,{useEffect,useRef,useState} from 'react';
import {request,groups} from './session.js';

const widgets=['History','Speed','Reachability','DNS'];
/** Read and persist display preferences and expose controls for switching panel positions. */
export function useDisplay(){
 const [prefs,set]=useState({theme:'Dark',compact:false,redact:true,order:widgets});
 const [error,E]=useState('');
 useEffect(()=>{request('/display').then(p=>{if(p?.order)set(p)}).catch(e=>E(e.message))},[]);
 useEffect(()=>{
  document.documentElement.dataset.theme=prefs.theme;
  document.documentElement.classList.toggle('tight',prefs.compact);
  prefs.order.forEach((key,i)=>document.documentElement.style.setProperty('--slot-'+key,i));
 },[prefs]);
 /** Apply preference changes to the current UI and persist the resulting settings through the backend. */
 function change(values){
  const updated={...prefs,...values};set(updated);
  request('/display',updated).then(()=>E('')).catch(e=>E(e.message));
 }
 /** Exchange two known dashboard panel names and save their new order. */
 function swap(from,to){
  if(!widgets.includes(from)||!widgets.includes(to))return;
  change({order:prefs.order.map(x=>x===from?to:x===to?from:x)});
 }
 return {prefs,change,swap,error};
}
/** Render controls for theme, density, redaction and dashboard panel order. */
export function Display({display}){
 const {prefs,change,swap,error}=display;
 return <section><h3>Workspace</h3><div className="probe-controls"><label>Theme<select value={prefs.theme} onChange={e=>change({theme:e.target.value})}>{['Dark','OLED','Light'].map(t=><option key={t}>{t}</option>)}</select></label>
 <label className="choice"><input type="checkbox" checked={prefs.compact} onChange={e=>change({compact:e.target.checked})}/>Compact layout</label>
 <label className="choice"><input type="checkbox" checked={prefs.redact} onChange={e=>change({redact:e.target.checked})}/>Redact dashboard exports</label></div>
 <p>Drag a panel heading onto another panel or select a position below. Ctrl + K opens quick navigation.</p>
 <div className="probe-controls">{prefs.order.map((key,i)=><label key={key}>{key}<select value={i} onChange={e=>swap(key,prefs.order[+e.target.value])}>{widgets.map((_,j)=><option key={j} value={j}>{j+1}</option>)}</select></label>)}</div>{error&&<p role="alert">{error}</p>}</section>
}

/** Show keyboard-driven navigation with a search field and matching pages. */
export function Palette({nav}){
 const ref=useRef(null),input=useRef(null),[query,Q]=useState('');
 const matches=groups.flatMap(g=>g[1]).filter(name=>(name==='Overview'?'Dashboard Overview':name).toLowerCase().includes(query.toLowerCase()));
 /** Navigate to the selected page and close the command palette. */
 function go(name){if(name){nav(name);ref.current.close()}}
 useEffect(()=>{
  /** Handle Ctrl or Command plus K unless another dialog is open. */
  function key(e){
   if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'){
    e.preventDefault();if(document.querySelector('dialog[open]'))return;
    Q('');ref.current.showModal();input.current.focus();
   }
  }
  window.addEventListener('keydown',key);return ()=>window.removeEventListener('keydown',key);
 },[]);
 return <dialog className="palette" aria-label="Quick navigation" ref={ref}><input ref={input} placeholder="Go to a tool…" value={query} onChange={e=>Q(e.target.value)} onKeyDown={e=>{if(e.key==='Enter')go(matches[0])}}/>
 {matches.map(name=><button key={name} onClick={()=>go(name)}>{name==='Overview'?'Dashboard':name}</button>)}{!matches.length&&<p>No matching tools</p>}</dialog>
}
