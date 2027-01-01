import {HopChart} from './workspace.jsx';
import React,{useState,useEffect} from 'react';
export {Graph} from './chart.jsx';
/** Render the active local utility and manage user-triggered or periodic snapshots. */
export function Tools({page,api,initialHost,record,restart}){
 const [data,D]=useState(null),[err,E]=useState(''),[host,H]=useState(initialHost||''),[cidr,C]=useState('192.168.1.0/24');
 const [running,B]=useState(false),job=React.useRef(null);
 const lastSockets=React.useRef(null);
 const targeted=page==='Traceroute'||page==='Subnet';
 /** Query the selected tool, publish the latest result, and mark newly observed TCP sockets when applicable. */
 async function read(){
  if(job.current)return;
  const controller=new AbortController();
  job.current=controller;B(true);E('');
  try{
   const paths={'Connections':'/connections','Wi-Fi':'/wifi','DHCP':'/lease','Subnet':'/subnet?cidr='+encodeURIComponent(cidr),'Traceroute':'/trace'};
   const result=await api(paths[page],page==='Traceroute'?{host}:undefined,controller.signal);
   if(!controller.signal.aborted){if(page==='Connections'&&Array.isArray(result)){
     /** Identify a connection row by process ID and both endpoints for snapshot comparison. */
     const key=r=>JSON.stringify([r.pid,r.local,r.remote]);
     const previous=lastSockets.current;
     D(result.map(r=>({...r,newlySeen:previous!==null&&!previous.has(key(r))})).sort((a,b)=>Number(b.newlySeen)-Number(a.newlySeen)));
     lastSockets.current=new Set(result.map(key));
    }else D(result);
    record(page,result)}
  }catch(e){if(!controller.signal.aborted)E(e.message)}
  finally{job.current=null;if(!controller.signal.aborted)B(false)}
 }
 useEffect(()=>{
  if(!targeted)read();
  const timer=page==='Connections'?setInterval(()=>{if(!document.hidden)read()},2500):null;
  return ()=>{clearInterval(timer);job.current?.abort()};
 },[]);
 return <section>{page==='Connections'&&<p>Refreshes every 2.5 seconds while visible. Newly observed sockets appear first. Direction comes from the Windows TCP handshake. The owning module identifies the local application or tagged Windows service.</p>}
 <div className="tool-run">
 {targeted&&<label>{page==='Subnet'?'IPv4 or IPv6 CIDR':'Destination host'}<input disabled={running} value={page==='Subnet'?cidr:host} onChange={e=>page==='Subnet'?C(e.target.value):H(e.target.value)}/></label>}
 <button disabled={running||(targeted&&!(page==='Subnet'?cidr:host).trim())} onClick={()=>targeted?restart(()=>{D(null);read()},data!==null):read()}>{targeted?'Run':'Refresh snapshot'}</button></div>
 {err&&<p role="alert">{err}</p>}{running&&<small>Updating…</small>}
 {page==='Connections'&&Array.isArray(data)&&<table><thead><tr>{['Direction','Process','Service / module','Port service','Local endpoint','Remote endpoint','State','PID'].map(x=><th key={x}>{x}</th>)}</tr></thead><tbody>{data.map((r,i)=><tr className={r.newlySeen?'new-socket':undefined} key={i}>{['direction','process','owner','port_service','local','remote','state','pid'].map(k=><td key={k}>{k==='direction'&&r.newlySeen&&<b>New · </b>}{r[k]}</td>)}</tr>)}</tbody></table>}
 {page==='Traceroute'&&data&&<><h3>Hop measurements</h3><p>{data.changed==null?'First route observation':data.changed.length?'Changed responding hops · '+data.changed.join(', '):'No changes among comparable replies'}. Load balancing can change hop addresses.</p><HopChart hops={data.hops}/>{data.hops.map(h=><div className="hop" key={h.hop}><b>{h.hop} · {h.address}</b><meter min="0" max={Math.max(1,...data.hops.map(x=>x.mean_ms||0))} value={h.mean_ms||0}/><span>{h.mean_ms??'—'} ms · jitter {h.jitter_ms??'—'} ms · {h.unanswered}/3 unanswered</span></div>)}<details><summary>Trace output</summary><pre>{data.output}</pre></details></>}
 {page==='Subnet'&&data&&Object.entries(data).map(([k,v])=><p key={k}>{k} · {v}</p>)}
 {typeof data==='string'&&<pre>{data}</pre>}</section>
}
