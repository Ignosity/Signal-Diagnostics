import React,{useState,useRef,useEffect} from 'react';
import {request} from './session.js';
import {Graph} from './workbench.jsx';

/** Return the mean of an array or null when no measurement exists. */
const avg=a=>a.length?a.reduce((x,y)=>x+y,0)/a.length:null;
/** Format a finite metric with its display unit or show an em dash for unavailable data. */
const show=(v,unit=' ms')=>Number.isFinite(v)?Number(v.toFixed(2))+unit:'—';
/**
 * Summarize ICMP rows into latency percentiles, jitter and observed loss.
 * Uses nearest-rank percentiles and excludes rows with unknown send outcomes from the loss denominator.
 */
export function summary(rows){
 const series=rows.map(r=>r.value).filter(Number.isFinite);
 const sorted=[...series].sort((a,b)=>a-b);
 /** Return a nearest-rank value from the sorted timed samples. */
 const percentile=p=>sorted[Math.ceil(p*sorted.length)-1];
 const count=rows.filter(r=>!r.error).length;
 return {Minimum:sorted[0],Average:avg(series),Median:percentile(.5),Maximum:sorted.at(-1),
  P95:percentile(.95),P99:percentile(.99),Jitter:avg(series.slice(1).map((x,i)=>Math.abs(x-series[i]))),
  Loss:count?100*(1-series.length/count):null};
}
/** Render named measurement values as a compact set of cards. */
function Stats({values}){
 return <div className="health-grid">{Object.entries(values).map(([name,value])=><div key={name}><small>{name}</small><h3>{value}</h3></div>)}</div>
}
/** Own a single-target ICMP series with bounded active duration and start, pause, stop, and reset controls. */
export function useStability(record){
 const [rows,setRows]=useState([]),[running,setRunning]=useState(false),[paused,setPaused]=useState(false),[error,setError]=useState('');
 const job=useRef(null);
 /** Abort an active stability run and optionally keep its measured samples in the report. */
 function stop(save=true){if(save&&job.current&&rows.length)record('Stability',{target:rows[0].target,summary:summary(rows),samples:rows});job.current?.abort();job.current=null;setPaused(false);setRunning(false)}
 useEffect(()=>stop,[]);
 /**
  * Sample one authorized ICMP target for the requested active seconds and record the result.
  * Paused time does not consume the requested duration.
  */
 async function start(target,seconds){
  if(job.current)return;
  const ctl=new AbortController();job.current=ctl;
  setRows([]);setError('');setRunning(true);
  let elapsed=0,items=[];
  try{
   while(elapsed<seconds*1000&&!ctl.signal.aborted){
    if(ctl.paused){await new Promise(r=>setTimeout(r,200));continue}
    const before=performance.now();
    const answer=await request('/sample',{name:'Ping',mode:'quick',options:{ping:target,timeout:3}},ctl.signal);
    if(ctl.signal.aborted)break;
    const value=answer.details.average_ms;
    items.push({at:Date.now(),value,target,status:answer.status,error:!Number.isFinite(value)&&(!answer.details.packets_sent||answer.details.packets_received>0)});
    setRows([...items]);
    await new Promise(r=>setTimeout(r,Math.max(0,1000-performance.now()+before)));
    elapsed+=performance.now()-before;
   }
  }catch(e){if(!ctl.signal.aborted)setError(e.message)}
  finally{if(job.current===ctl){stop(false);if(items.length)record('Stability',{target,summary:summary(items),samples:items})}}
 }
 return {
  start,stop,rows,running,paused,error,
  /** Abort sampling and discard the transient stability report and error. */
  reset(){stop(false);setRows([]);setError('')},
  /** Toggle scheduling of new ICMP samples without resetting the active run. */
  pause(){if(job.current){job.current.paused=!paused;setPaused(!paused)}}
 };
}
/** Render endpoint and duration controls, summary statistics and the stability chart. */
export function Stability({test,defaultHost,enabled,restart}){
 const [target,setTarget]=useState(defaultHost||''),[duration,setDuration]=useState(30),[custom,setCustom]=useState(90);
 const {rows,running,paused,error}=test;
 const seconds=duration||custom;
 const stats=summary(rows);
 return <section><div className="tool-run">
 <label>Authorized ICMP host<input value={target} disabled={running} placeholder={defaultHost} onChange={e=>setTarget(e.target.value)}/></label>
 <label>Duration<select disabled={running} value={duration} onChange={e=>setDuration(+e.target.value)}>{[30,60,300,0].map(n=><option key={n} value={n}>{n?n+' seconds':'Custom'}</option>)}</select></label>
 {!duration&&<label>Seconds<input disabled={running} type="number" min="5" max="300" value={custom} onChange={e=>setCustom(+e.target.value)}/></label>}
 {running?<><button onClick={test.pause}>{paused?'Resume':'Pause'}</button><button onClick={()=>{test.stop()}}>Stop</button></>:<button className="primary" disabled={!enabled||!(target||defaultHost)?.trim()||seconds<5||seconds>300||!Number.isInteger(seconds)} onClick={()=>restart(()=>test.start((target||defaultHost).trim(),seconds),!!rows.length)}>Start stability test</button>}
 </div>{error&&<p role="alert">{error}</p>}
 <Stats values={Object.fromEntries(Object.entries(stats).map(([k,v])=>[k,show(v,k==='Loss'?'%':' ms')]))}/>
 <Graph live={running} series={[{name:'ICMP',unit:'ms',points:rows.filter(r=>Number.isFinite(r.value))}]}/>
 <p>{rows.length} samples · {rows[0]?.target||'No target measured'} · One echo per second at most. Loss excludes unknown send counts. Tail percentiles are less reliable with fewer than 100 replies.</p></section>
}
/** Present Bufferbloat endpoints for review and display available results for each phase. */
export function LoadPanel({resolve,enabled,record,onBytes,restart,previous}){
 const [targets,setTargets]=useState(null),[result,setResult]=useState(previous?.details||null),[error,setError]=useState(''),[busy,setBusy]=useState(false);
 const ctl=useRef(null);
 useEffect(()=>()=>ctl.current?.abort(),[]);
 /** Resolve the upload and download endpoints or submit the reviewed load test and record its result. */
 async function act(){
  const controller=new AbortController();ctl.current=controller;
  setBusy(true);setError('');
  try{
   if(!targets){setResult(null);const options=await resolve();if(!options.upload_url)throw Error('Configure an upload endpoint in Speed first.');setTargets(options);return}
   setResult(null);const sample=await request('/sample',{name:'Speed',mode:'load',confirmed:true,options:targets},controller.signal);
   onBytes(sample.details);record('Bufferbloat',sample);setResult(sample.details);setTargets(null)
  }catch(e){if(!controller.signal.aborted)setError(e.message)}
  finally{setBusy(false)}
 }
 const load=result?.load;
 return <section><h2>Latency under load</h2><p>Uses the Speed tab’s endpoints. Four concurrent transfers can interrupt calls. Up to 48 MiB down and 24 MiB up. Each phase probes its own host.</p>
 {targets&&<><p>GET · {targets.speed_url}</p><p>POST · {targets.upload_url}</p></>}
 <div className="actions"><button className="primary" disabled={!enabled||busy} onClick={()=>targets?restart(act,!!previous):act()}>{busy?'Working…':targets?'Authorize & run load test':'Review endpoints'}</button>{targets&&!busy&&<button onClick={()=>setTargets(null)}>Cancel</button>}</div>
 {error&&<p role="alert">{error}</p>}
 {load&&<><h3>Overall grade · {load.grade||'Inconclusive'}</h3>
 {!load.grade&&<p>Both phases need three idle probes and two replies during transfer for an overall grade.</p>}
 {['download','upload'].map(direction=>{
  const phase=load[direction];
  return <div key={direction}><h3>{direction==='download'?'Download':'Upload'} · {phase.grade||'Inconclusive'}</h3>
   <Stats values={{Idle:show(phase.idle_ms),Loaded:show(phase.median_ms),Added:show(phase.added_ms),Throughput:show(phase.rate_mbps,' Mbps')}}/>
   <p>{phase.host} · {phase.idle_samples?.length||0} idle / {phase.samples.length} loaded samples · {show(phase.bytes/1048576,' MiB')} transferred</p>
   {phase.error&&<p role="alert">{phase.error}</p>}
  </div>
 })}</>}
 <small>A+ below 5 ms · A below 15 · B below 30 · C below 60 · D below 100 · F 100+. A short transfer may not saturate a fast link.</small></section>
}
/** Compare stored hourly metrics across the selected period and show recurring slowdown evidence. */
export function Trends(){
 const [rows,setRows]=useState([]),[metric,setMetric]=useState('Ping'),[days,setDays]=useState(7),[error,setError]=useState('');
 /** Read local trend rows from the API and update the chart or error message. */
 const refresh=()=>request('/trends').then(setRows).catch(e=>setError(e.message));
 useEffect(()=>{refresh()},[]);
 const unit=['Download','Upload'].includes(metric)?'Mbps':metric==='Loss'?'%':'ms';
 const points=rows.filter(r=>r.metric===metric&&r.at>=Date.now()-days*86400000).map(r=>({...r,target:r.count+' samples',status:'Mean',label:new Date(r.at).toLocaleString()}));
 const count=points.reduce((a,r)=>a+r.count,0);
 const mean=points.reduce((a,r)=>a+r.value*r.count,0)/count;
 const previous=rows.filter(r=>r.metric===metric&&r.at<Date.now()-days*86400000&&r.at>=Date.now()-days*172800000);
 const before=previous.reduce((a,r)=>a+r.value*r.count,0)/previous.reduce((a,r)=>a+r.count,0);
 const byHour=Array.from({length:24},(_,h)=>points.filter(p=>new Date(p.at).getHours()===h));
 const slow=byHour.map((group,h)=>({h,average:avg(group.map(p=>p.value)),days:group.length})).filter(g=>g.days>=3).sort((a,b)=>a.average-b.average);
 const dip=metric==='Download'&&slow.length>=4&&slow[0].average<mean*.75?slow[0]:null;
 const hours=Array.from({length:24},(_,hour)=>({hour,value:avg(points.filter(p=>new Date(p.at).getHours()===hour).map(p=>p.value))})).filter(h=>h.value!=null);
 return <section><div className="row"><h2>Hourly averages</h2><select value={metric} onChange={e=>setMetric(e.target.value)}>{['Ping','Jitter','Loss','Download','Upload','Web','TCP','DNS',...new Set(rows.map(r=>r.metric).filter(k=>k.includes(' · ')))].map(m=><option key={m}>{m}</option>)}</select>
 <select value={days} onChange={e=>setDays(+e.target.value)}>{[1,7,30,90].map(n=><option key={n} value={n}>{n} days</option>)}</select><button onClick={refresh}>Refresh</button></div>
 {error&&<p role="alert">{error}</p>}
 <Stats values={{Samples:count,Average:show(mean,' '+unit),Change:show(mean-before,' '+unit),Minimum:show(Math.min(...points.map(p=>p.low)),' '+unit),Maximum:show(Math.max(...points.map(p=>p.high)),' '+unit)}}/>
 <Graph series={[{name:metric,points,unit}]}/>
 {dip&&<p role="status">Recurring slowdown around {dip.h}:00 · {show(dip.average,' Mbps')} across {dip.days} hourly observations, {Math.round(100*(1-dip.average/mean))}% below the overall sample mean. Compare the same endpoint and gateway before attributing this to the ISP.</p>}
 <h3>Average by local hour</h3>{hours.map(h=><div className="hour-row" key={h.hour}><span>{h.hour}:00</span><meter min="0" max={Math.max(.1,...hours.map(v=>v.value))} value={h.value}/><span>{show(h.value,' '+unit)}</span></div>)}
 <p>Change compares the preceding equal period. Core checks combine targets. Regional series are separated by protocol. Local numeric summaries are retained for 90 days, separately from session data. Empty hours are unmeasured.</p>
 <button onClick={async()=>{if(window.confirm('Delete local trends and route comparison baselines?'))try{await request('/erase-trends',{confirm:true});setRows([])}catch(e){setError(e.message)}}}>Erase trends & route baselines</button></section>
}
