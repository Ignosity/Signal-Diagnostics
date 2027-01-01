import React,{useEffect,useRef,useState} from 'react';
import {request} from './session.js';

/** Render a latency in milliseconds or label the absence of a reply. */
const ms=n=>n==null?'No reply':n.toFixed(1)+' ms';
/** Format a saved timestamp using the user's local date and time settings. */
const stamp=t=>new Date(t).toLocaleString();

/** Turn network observations and current checks into evidence-backed findings and a simple pass score. */
export function assess(link,results){
 const findings=[],checks=[];
 /** Append a diagnostic finding with its evidence and suggested next action. */
 function add(title,reason,action){findings.push({title,reason,action})}
 if(link?.detection_failed)add('Adapter unknown','Windows could not read the active interface.','Refresh detected targets in Settings.');
 else if(link&&!link.adapter)add('No routed adapter detected','No connected adapter with a usable address was found.','Check the cable or Wi-Fi connection and refresh detected targets.');
 if(link?.wired&&link.rate){
  const slow=link.rate<=10||link.rate<link.peak;
  checks.push(!slow);
  if(slow)add('Reduced Ethernet speed',link.adapter+' reports '+link.rate+' Mbps.'+(link.peak>link.rate?' The highest recorded rate was '+link.peak+' Mbps.':''),'Check the Ethernet cable, switch port and adapter negotiation settings. Link speed can limit throughput.');
 }
 const peers=Object.values(link?.peers||{});
 const replies=peers.filter(v=>v!=null).length;
 peers.forEach(v=>checks.push(v!=null));
 if(peers.length&&!replies){
  if(link.gateway_ms!=null)add('Gateway reachable, external checks failed','Both external TCP checks failed while the gateway replied.','Check the router’s internet status and firewall rules. Upstream disruption or filtering is possible.');
  else add('Connectivity unclear','External checks and the gateway did not return usable timings.','Check local connectivity and whether the network permits these probes.');
 }else if(replies){
  if(replies<peers.length)add('One external target failed','Another external address responded.','Check destination-specific filtering before treating this as an outage.');
  if(link.gateway&&link.gateway_ms==null)add('Gateway did not answer ping','External TCP connectivity still works.','The router may filter ICMP. No action is required if service is normal.');
  if(link.gateway_ms>30)add('Elevated gateway latency','Local round trip averaged '+ms(link.gateway_ms)+'.','Repeat when idle and compare wired and wireless connections.');
 }
 for(const key of ['DNS','Web','TCP','Ping']){
  const sample=results[key]?.samples?.at(-1);
  if(!sample)continue;
  if(['PASS','FAIL'].includes(sample.status))checks.push(sample.status==='PASS');
  if(sample.status==='PASS')continue;
  const alternate=sample.details?.comparisons?.some(r=>r.mean_answer_ms!=null);
  if(key==='DNS'&&alternate)add('System DNS differs','Another resolver answered for '+sample.target+' while system DNS did not.','Check VPN, split DNS and resolver policy before changing DNS settings.');
  else add(key+' · '+sample.status,sample.message,key==='Ping'?'ICMP may be filtered. Compare with TCP or HTTPS.':'Verify the target and compare with the other connectivity checks.');
 }
 return {findings,count:checks.length,score:checks.length>=3?Math.round(100*checks.filter(Boolean).length/checks.length):null};
}

/** Coordinate on-demand or periodic reachability and ethernet observations while the app stays open. */
export function useHealth(profile){
 const [watchIP,trackIP]=useState(false);
 const [sample,setSample]=useState(null),[watch,setWatch]=useState(false),[busy,setBusy]=useState(false),[error,setError]=useState('');
 const job=useRef(null);
 /** Cancel browser waiting and disable further health sampling. */
 function stop(){
  setWatch(false);job.current?.abort();job.current=null;setBusy(false);
 }
 /** Stop monitoring and clear the current peer measurements and errors. */
 function reset(){
  stop();setError('');
  setSample(old=>old?{...old,state:'Not checked',gateway_ms:null,peers:{}}:null);
 }
 useEffect(()=>{stop();setSample(null);setError('');return ()=>job.current?.abort()},[profile]);
 /** Read one health observation from the backend and pause monitoring if the gateway changed. */
 async function check(){
  if(job.current||!profile)return;
  const ctl=new AbortController();job.current=ctl;setBusy(true);setError('');
  try{
   const value=await request('/health',{gateway:profile.gateway,watch_ip:watchIP},ctl.signal);
   if(!ctl.signal.aborted){
    setSample(value);
    if(value.changed){setWatch(false);setError('Gateway changed. Restore detected targets in Settings before restarting.')}
   }
  }catch(e){if(!ctl.signal.aborted){setError(e.message);if(!/busy/i.test(e.message))setWatch(false)}}
  finally{if(job.current===ctl){job.current=null;setBusy(false)}}
 }
 useEffect(()=>{
  if(!watch)return;
  const timer=setInterval(check,30000);
  return ()=>clearInterval(timer);
 },[watch,profile,watchIP]);
 return {
  watchIP,trackIP,link:sample||profile?.health,watch,busy,error,check,reset,
  /** Stop monitoring, or start it with an immediate check and periodic samples. */
  toggle:()=>{if(watch)stop();else{setWatch(true);check()}}
 };
}

/**
 * Estimate gaming, streaming, browsing and call quality from current measurements.
 * Uses an external target when available and identifies metrics missing from a provisional rating.
 */
function suitability(monitor, results, stability, bufferbloat) {
 const speed=results.Speed?.samples.at(-1)?.details;
 const latestPing=results.Ping?.samples.at(-1);
 const gateway=monitor.link?.gateway;
 const pingSamples=latestPing?.target&&latestPing.target!==gateway
  ? results.Ping.samples.filter(sample=>sample.target===latestPing.target) : [];
 const counts=pingSamples.map(sample=>sample.details).filter(d=>
  Number.isFinite(d.packets_sent)&&Number.isFinite(d.packets_received));
 const sent=counts.reduce((sum,d)=>sum+d.packets_sent,0);
 const received=counts.reduce((sum,d)=>sum+d.packets_received,0);
 const pingLoss=sent>=3?100*(sent-received)/sent:null;
 const roundTrips=pingSamples.flatMap(sample=>sample.details.round_trip_ms||[]).filter(Number.isFinite);
 const pingJitter=roundTrips.length>=2
  ? roundTrips.slice(1).reduce((sum,value,i)=>sum+Math.abs(value-roundTrips[i]),0)/(roundTrips.length-1)
  : pingSamples.at(-1)?.details?.jitter_ms;
 const stable=stability.target&&stability.target!==gateway?stability:{};
 const peers=Object.values(monitor.link?.peers||{}).filter(Number.isFinite);
 const useStability=Number.isFinite(stable.Median);
 const usePing=pingSamples.length>0&&Number.isFinite(results.Ping?.avg);
 const latency=useStability?stable.Median:usePing?results.Ping.avg:peers.length?Math.min(...peers):null;
 const jitter=useStability?stable.Jitter:usePing?pingJitter:null;
 const loss=useStability?(stable.count>=3?stable.Loss:null):usePing?pingLoss:null;
 const source=useStability?'Stability ICMP':usePing?'Ping ICMP':peers.length?'External TCP':'';
 const down=speed?.download_mbps??bufferbloat?.download_mbps;
 const up=speed?.upload_mbps??bufferbloat?.upload_mbps;

 /** Select the worst available threshold rating and mark estimates when evidence is incomplete. */
 function rating(metrics, {requireLatency=false, requireThroughput=false}={}) {
  const available=metrics.filter(([,value])=>Number.isFinite(value));
  const missing=metrics.filter(([,value])=>!Number.isFinite(value)).map(([name])=>name);
  if(!available.length||(requireLatency&&!Number.isFinite(latency))||
    (requireThroughput&&!Number.isFinite(down)&&!Number.isFinite(up))){
   return {label:'More data needed', notes:'Measure '+missing.join(', ')+'.'};
  }
  const worst=Math.max(...available.map(([,value,good,fair])=>value<=good?0:value<=fair?1:2));
  const label=['Good','Fair','Poor'][worst]+(missing.length?' (estimate)':'');
  const evidence=requireLatency&&source?source:'';
  return {label, notes:[evidence, missing.length?'Missing '+missing.join(', '):''].filter(Boolean).join(' · ')};
 }

 return {
  Gaming:rating([['latency',latency,60,120],['jitter',jitter,10,25],['loss',loss,1,3]], {requireLatency:true}),
  Streaming:rating([['download',Number.isFinite(down)?-down:null,-25,-5]]),
  Browsing:rating([['web response',results.Web?.avg,500,1500],['DNS',results.DNS?.avg,100,300]]),
  'Video calls':rating([['upload',Number.isFinite(up)?-up:null,-4,-1],['download',Number.isFinite(down)?-down:null,-4,-1],
   ['latency',latency,100,200],['jitter',jitter,20,40],['loss',loss,1,3]], {requireLatency:true,requireThroughput:true})
 };
}

/** Render connection state, suitability, troubleshooting findings and saved link event summaries. */
export function HealthPanel({monitor,analysis,enabled,results,stability,bufferbloat}){
 const uses=suitability(monitor,results,stability,bufferbloat);

 const {link,watch,busy,error,check,toggle}=monitor;
 const durations=link?.events?.map(([,event])=>event.match(/recovered after about (\d+) s/)?.[1]).filter(Boolean).map(Number)||[];
 if(!link)return <section>Waiting for adapter information…</section>;
 return <>
 <section><div className="row"><h2>{watch?'Monitoring · 30 s':link.state} {analysis.score!=null&&' · '+analysis.score+'/100'}</h2>
 <div className="actions"><button disabled={!enabled||busy||watch||link.changed} onClick={check}>{busy?'Checking…':'Check now'}</button>
 <button className="primary" disabled={!enabled||link.changed||(!watch&&busy)} onClick={toggle}>{watch?'Stop monitoring':'Start monitoring'}</button></div></div>
 <p>Checks send two pings to {link.gateway||'the detected gateway when available'} and connect to 1.1.1.1 and 8.8.8.8 on TCP 443. Monitoring runs while this app is open. Browser sleep may delay samples.</p>
 <label className="choice"><input type="checkbox" checked={monitor.watchIP} disabled={watch||busy} onChange={e=>monitor.trackIP(e.target.checked)}/> Detect public IP changes via speedtest.net every five minutes during checks. Addresses stay in memory. {monitor.watchIP&&link.ip_status}</label>
 {error&&<p role="alert">{error}</p>}
 <div className="health-grid">{[[link.adapter||'Adapter',link.rate?link.rate+' Mbps':'Unknown'],['Gateway',!Object.keys(link.peers).length||!link.gateway?'—':ms(link.gateway_ms)],...Object.entries(link.peers).map(([ip,value])=>[ip,ms(value)])].map(([name,value])=><div key={name}><small>{name}</small><h3>{value}</h3></div>)}</div>
 <small>Snapshot · {stamp(link.stamp)} · Score is the pass percentage across {analysis.count} available checks. Minimum three. Includes wired link, external TCP targets and latest conclusive DNS, web, TCP and ping tests.</small></section>
 <section><h2>Connection suitability</h2><div className="health-grid">{Object.entries(uses).map(([label,value])=><div key={label}><small>{label}</small><h3>{value.label}</h3>{value.notes&&<small>{value.notes}</small>}</div>)}</div>
 <p>Run Ping or Stability to an external host to measure jitter and loss. Run Speed or Bufferbloat for upload and download readings.</p></section>
 <section><h2>Findings</h2>{analysis.findings.map(f=><div className="health-note" key={f.title}><strong>{f.title}</strong><p>{f.reason} {f.action}</p></div>)}
 {!analysis.findings.length&&<p>{analysis.count>=3?'No issues detected in the available checks.':'Run a check to assess the connection.'}</p>}</section>
 <section><h2>Link and outage history</h2>
 <p>{durations.length} recoveries · {durations.reduce((a,b)=>a+b,0)} s estimated disruption · {Math.max(0,...durations)} s longest in displayed events</p><p>Two consecutive failed external checks at least 20 seconds apart flag a possible outage. Times reflect observations. The last 40 of up to 250 local events are shown.</p>
 {link.events.map(([time,text],i)=><div className="health-event" key={i}><small>{stamp(time)}</small>{text}</div>)}
 {!link.events.length&&<p>No changes recorded.</p>}</section></>
}
