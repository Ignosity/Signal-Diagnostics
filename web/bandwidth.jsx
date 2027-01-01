import React,{useState,useEffect} from 'react';
import {request} from './session.js';
/** Show opt-in Windows IPv4 TCP bandwidth sampling, measured coverage and permission errors. */
export function Bandwidth({enabled}){
 const [data,D]=useState(null),[active,A]=useState(false),[error,E]=useState('');
 useEffect(()=>{
  if(!active)return;
  const ctl=new AbortController();let timer;
  /** Request one counter sample, display it, and schedule the next sample while monitoring remains active. */
  async function tick(){
   try{
    const result=await request('/app-rates',{confirmed:true},ctl.signal);
    if(ctl.signal.aborted)return;
    D(result);
    if(result.total&&!result.measured){E('No readable TCP data counters were already enabled.');A(false);return}
    timer=setTimeout(tick,2000);
   }catch(e){if(!ctl.signal.aborted){E(e.message);A(false)}}
  }
  tick();return ()=>{clearTimeout(timer);ctl.abort()};
 },[active]);
 return <section><div className="row"><h2>Application bandwidth</h2><button disabled={!enabled} onClick={()=>{E('');A(!active)}}>{active?'Stop counters':'Read TCP counters'}</button></div>
 <p>Samples up to 256 established external IPv4 TCP sockets. Signal reads counters already enabled by Windows. Short connections, UDP, IPv6 and loopback are excluded.</p>
 {error&&<p role="alert">{error}</p>}
 {data&&<><small>{data.measured} of {data.total} sockets measured</small><table><thead><tr>{['Process','PID','Download Mbps','Upload Mbps','Sockets'].map(k=><th key={k}>{k}</th>)}</tr></thead><tbody>{data.apps.map(r=><tr key={r.pid}><td>{r.process}</td><td>{r.pid}</td><td>{r.down.toFixed(3)}</td><td>{r.up.toFixed(3)}</td><td>{r.sockets}</td></tr>)}</tbody></table></>}</section>
}
