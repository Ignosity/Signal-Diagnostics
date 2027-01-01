import React,{useEffect,useRef,useState} from 'react';
import {footer,request} from './session.js';
import {ResultView} from './result.jsx';

const keys=['Gateway','DNS','TCP','Web'];
const nextSteps={
 Gateway:'Check the local link and gateway. Some gateways silently drop ICMP.',
 DNS:'Compare the configured resolver with another approved resolver.',
 TCP:'Check the target port and any local firewall, VPN, or proxy settings.',
 Web:'Inspect the returned HTTP status or TLS error.'
};

/** Normalize a website URL and form the explicit gateway, DNS, TCP and web options for a guided check. */
function targetOptions(value, profile){
 const url=new URL(value.includes('://')?value:'https://'+value);
 if(!['https:','http:'].includes(url.protocol)||url.username||url.password)throw Error('Enter an HTTP or HTTPS URL without credentials.');
 const hostname=url.hostname.replace(/^\[|\]$/g,'');
 return {timeout:8,ping:profile.gateway,dns:hostname,dns_servers:[],tcp_host:hostname,
  tcp_port:Number(url.port)||(url.protocol==='https:'?443:80),website:url.href};
}
/**
 * Run the corresponding guided checks and return each result keyed by display name.
 * Monitoring uses a smaller subset than a one-off check. Aborted requests stop the sequence.
 */
async function checks(url,profile,watch,signal,step){
 const options=targetOptions(url,profile), samples={};
 for(const key of (watch?['Gateway','DNS','Web']:keys)){
  if(signal.aborted)throw new DOMException('Stopped','AbortError');
  step(key);
  if(key==='Gateway'&&!options.ping){samples[key]={status:'INCONCLUSIVE',message:'No default gateway was detected.'};continue}
  if(key==='DNS'&&(/^[\d.]+$/.test(options.dns)||options.dns.includes(':'))){samples[key]={status:'INCONCLUSIVE',message:'The target already uses an IP address.'};continue}
  const name={Gateway:'Ping',DNS:'DNS',TCP:'TCP',Web:'Web'}[key];
  const fields={Ping:['ping'],DNS:['dns','dns_servers'],TCP:['tcp_host','tcp_port'],Web:['website']}[name];
  try{samples[key]=await request('/sample',{name,options:{timeout:options.timeout,...Object.fromEntries(fields.map(f=>[f,options[f]]))}},signal)}
  catch(e){if(signal.aborted)throw e;samples[key]={status:'INCONCLUSIVE',message:e.message};}
 }
 return samples;
}
/** Capture network context relevant to a guided report. */
function context(profile){
 return {adapter:profile.adapter,local_ip:profile.local_ip,gateway:profile.gateway,dns_servers:profile.resolvers,
  vpn:profile.windows_context?.vpn,proxy:profile.windows_context?.proxy};
}
/** Format an ISO date for the user's local timezone and locale. */
const time=t=>new Date(t).toLocaleString();
/** Extract the available primary timing from a result for comparisons. */
function measure(row){
 const d=row?.details||{};
 return d.average_ms??d.elapsed_ms??d.system?.elapsed_ms??null;
}
/** Download a JSON report in the browser and release the temporary object URL. */
function download(data){
 const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));
 const a=document.createElement('a');a.href=url;a.download='signal-report.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
/** Flatten a guided or dashboard report into comparable metric rows. */
function comparison(report){
 if(report?.samples)return Object.entries(report.samples).map(([check,r])=>({check,status:r.status,measurement:measure(r),unit:'ms'}));
 return Object.entries(report?.results||{}).map(([check,r])=>({check,status:r.status,measurement:r.avg??null,unit:r.unit}));
}
/** Build a redacted export from outcomes, numeric measurements and a reduced event timeline. */
function shareable(report){
 return {mode:'Live',footer,redaction:'Outcome and numeric measurements only. Targets, identifiers, context, and raw output omitted.',
   checks:comparison(report),timeline:(report?.timeline||[]).map(r=>({check:r.check,status:r.status,time:r.time}))};
}
/** Preview and export a report, with the redacted option selected by default. */
export function ShareReport({report}){
 const [open,O]=useState(false),[redacted,R]=useState(true),[message,M]=useState('');
 const output=redacted?shareable(report):{...report,footer};
 const summary=comparison(report).map(row=>row.check+' · '+row.status+(row.measurement!=null?' · '+row.measurement+' '+(row.unit||''):'')).join('\n');
 return <><div className="actions"><button onClick={()=>O(!open)}>{open?'Close report preview':'Preview report'}</button><button onClick={async()=>{try{await navigator.clipboard.writeText(summary||'No measurements');M('Summary copied.')}catch{M('Clipboard unavailable. Open report preview to select the text.')}}}>Copy summary</button></div>
 {message&&<p role="status">{message}</p>}{open&&<div className="engineeringResult"><label><input type="checkbox" checked={redacted} onChange={e=>R(e.target.checked)}/> Redact identifiers and raw output</label><ResultView value={output}/><button onClick={()=>download(output)}>Download JSON</button></div>}</>;
}
/** Run or monitor website diagnostics and render the captured findings and timeline. */
export function Guided({profile,policy,record,restart}){
 const [watch,setWatch]=useState(false);
 const [target,T]=useState(''),[running,B]=useState(false),[current,C]=useState(''),[error,E]=useState(''),[report,R]=useState(null),[name,N]=useState('');
 const job=useRef(null);
 useEffect(()=>()=>job.current?.abort(),[]);
 /** Execute the guided workflow, record status transitions, and repeat while monitoring stays enabled. */
 async function run(){
  if(job.current)return;
  E('');B(true);R(null);
  const controller=new AbortController();job.current=controller;const {signal}=controller;
  let timer;const previous={},timeline=[];
  try{
   const local=await request('/profile',undefined,signal);
   const options=targetOptions(target,local);
   do{
    const samples=await checks(options.website,local,watch,signal,C);
    if(signal.aborted)break;
    for(const [check,row] of Object.entries(samples)){
     if(previous[check]!==row.status)timeline.push({check,status:row.status,prior:previous[check],time:new Date().toISOString()});
     previous[check]=row.status;
    }
    const value={target:options.website,time:new Date().toISOString(),context:context(local),samples,timeline:timeline.slice(-200)};
    R(value);record(watch?'Incident timeline':'Website check',value);
    if(watch){
     C('Waiting for next check');
     await new Promise(resolve=>{
      /** Wake the monitoring delay early by clearing its timer and removing the abort listener. */
      const stop=()=>{clearTimeout(timer);signal.removeEventListener('abort',stop);resolve()};
      timer=setTimeout(stop,15000);signal.addEventListener('abort',stop,{once:true});
     });
    }
   }while(watch&&!signal.aborted);
  }catch(e){if(!signal.aborted)E(e.message)}
  finally{clearTimeout(timer);job.current=null;B(false);C('')}
 }
 const first=keys.find(k=>report?.samples[k]?.status==='FAIL');
 return <><section><div className="tool-run"><label>Mode<select disabled={running} value={watch?'monitor':'once'} onChange={e=>{setWatch(e.target.value==='monitor');R(null)}}><option value="once">Check once</option><option value="monitor">Monitor changes</option></select></label><label>Website URL<input disabled={running} value={target} placeholder="https://example.com" onChange={e=>T(e.target.value)}/></label><button className="primary" disabled={!running&&(!profile||!policy?.accepted||!target.trim())} onClick={()=>running?job.current?.abort():restart(run,!!report)}>{running?'Stop':watch?'Start monitoring':'Run website check'}</button></div>
 {running&&<p role="status">{current||'Detecting network context'}</p>}{error&&<p role="alert">{error}</p>}</section>
 {report&&<><section><h3>Findings</h3>{first&&<p>{first} was the first recorded failure. {nextSteps[first]}</p>}{!first&&<p>{Object.values(report.samples).every(r=>r.status==='PASS')?'All measured checks passed.':'Some checks returned inconclusive results. Inspect the evidence below.'}</p>}
 {Object.entries(report.samples).map(([key,row])=><details key={key}><summary>{key} · {row.status} · {row.message}</summary><ResultView value={row.details}/></details>)}
 <details><summary>Network context</summary><ResultView value={report.context}/></details></section>
 {watch&&<section><h3>State changes</h3><table><thead><tr><th>Observed</th><th>Check</th><th>Status</th></tr></thead><tbody>{[...report.timeline].reverse().map((event,i)=><tr key={i}><td>{time(event.time)}</td><td>{event.check}</td><td>{event.prior?event.prior+' → ':''}{event.status}</td></tr>)}</tbody></table></section>}
 <section><div className="tool-run"><label>Baseline name<input maxLength={80} value={name} onChange={e=>N(e.target.value)}/></label><button disabled={!name.trim()} onClick={()=>request('/history',{name,report}).then(()=>N('')).catch(e=>E(e.message))}>Save baseline</button></div><ShareReport report={report}/></section></>}
 </>;
}
/** List, save, and compare named reports using the local history API. */
export function RunHistory({report}){
 const [rows,S]=useState([]),[left,L]=useState(null),[right,R]=useState(null),[name,N]=useState(''),[error,E]=useState('');
 /** Refresh the list of stored run summaries. */
 const refresh=()=>request('/history').then(S).catch(e=>E(e.message));
 useEffect(()=>{refresh()},[]);
 /** Load a report by ID into the chosen comparison slot or clear the slot if no ID is selected. */
 async function load(id,set){if(!id){set(null);return}try{set(await request('/history?id='+id));E('')}catch(e){E(e.message)}}
 /** Write the current report as a named baseline and refresh the list. */
 async function save(){try{await request('/history',{name,report});N('');await refresh()}catch(e){E(e.message)}}
 return <><section><div className="tool-run"><label>Baseline name<input maxLength={80} value={name} onChange={e=>N(e.target.value)}/></label><button disabled={!report||!name.trim()} onClick={save}>Save dashboard run</button></div>{error&&<p role="alert">{error}</p>}</section><div className="hero">
 {[[left,L,'First run'],[right,R,'Second run']].map(([item,set,label])=><section key={label}><label>{label}<select value={item?.id||''} onChange={e=>load(e.target.value,set)}><option value="">Select a saved baseline</option>{rows.map(r=><option key={r.id} value={r.id}>{r.name} · {time(r.saved)}</option>)}</select></label>{item&&<><ResultView value={comparison(item.report)}/><details><summary>Network context</summary><ResultView value={item.report.context}/></details>{item.report.timeline&&<details><summary>Incident timeline</summary><ResultView value={item.report.timeline}/></details>}<ShareReport report={item.report}/></>}</section>)}
 </div></>;
}
