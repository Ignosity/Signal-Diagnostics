import {About} from './about.jsx';
import {Bandwidth} from './bandwidth.jsx';
import {useStability,Stability,LoadPanel,Trends,summary} from './advanced.jsx';
import {useDisplay,Display,Palette} from './display.jsx';
import {HealthPanel,useHealth,assess} from './health.jsx';
import {ProbeMap,useSurvey} from './regionping.jsx';
import {Activity, LayoutDashboard, Globe, Gamepad2, History, Network, Radio, Server, Cable, ShieldCheck, Gauge, Route, Plug, Wifi, ListTree, Calculator, Settings, Info} from 'lucide-react';
import {RegionPing} from './regionping.jsx';
import {GamePing} from './gameping.jsx';
import {Guided,RunHistory,ShareReport} from './guidance.jsx';
import {groups,native,request,footer} from './session.js';
import {ResultView} from './result.jsx';
import {Graph,Tools} from './workbench.jsx';
const tools=['Connections','Traceroute','Wi-Fi','DHCP','Subnet'];
import React,{useEffect,useRef,useState} from 'react';
import {createRoot} from 'react-dom/client';
import {flushSync} from 'react-dom';

const names=['Interfaces','DNS','Ping','TCP','Web','Speed'];
const titles={Overview:'Connection overview',Settings:'Test settings',Interfaces:'Network interfaces',DNS:'DNS comparison',Ping:'Ping latency',TCP:'TCP connectivity',Web:'Website reachability',Speed:'Transfer speed'};
const icons={Overview:'◈',Settings:'⚙',Interfaces:'▤',DNS:'◎',Ping:'⌁',TCP:'⇄',Web:'◉',Speed:'↗'};
const units={Interfaces:'adapters',DNS:'ms',Ping:'ms',TCP:'ms',Web:'ms',Speed:'Mbps'};
const fields={Interfaces:[],DNS:['dns','dns_servers'],Ping:['ping'],TCP:['tcp_host','tcp_port'],Web:['website'],Speed:['speed_url','upload_url']};
const labels={dns:'Domain',dns_servers:'Comparison resolver IPs',ping:'Ping host',tcp_host:'TCP host',tcp_port:'TCP port',website:'Website URL',upload_url:'Upload URL (POST)',speed_url:'Download URL',timeout:'Timeout per sample (seconds)'};
/** Return the arithmetic mean, or null for an empty array. */
const mean=a=>a.length?a.reduce((x,y)=>x+y,0)/a.length:null;
/** Format a numeric result for the user's locale or show an em dash for missing data. */
const fmt=n=>n==null?'—':Number(n.toFixed(2)).toLocaleString();
/** Return a promise that resolves after the requested milliseconds. */
const sleep=ms=>new Promise(ok=>setTimeout(ok,ms));
/** Extract the graph's primary value from one backend diagnostic result. */
function metric(r){const d=r.details;return ({Interfaces:d.adapters?.length,DNS:d.system?.outcome==='ANSWER'?d.system.elapsed_ms:null,Ping:d.average_ms,TCP:d.elapsed_ms,Web:d.elapsed_ms,Speed:d.download_mbps})[r.test];}
const restartMessage='This tab is connected to an older local service. Open Network Diagnostic.pyw and use the newly opened tab.';
const descriptions={
 Stability:'Measure jitter, loss and latency percentiles for 5–300 seconds.',
 Bufferbloat:'Compare idle and loaded TCP latency on your configured speed endpoint.',
 Trends:'Compare locally recorded network performance across hours, days and weeks.',
 Overview:'Run the six core checks. For intermittent problems, open Website check. Select a chart point to see its target, time, and measured value.',
 Interfaces:'Read adapter status and local IPv4 and IPv6 addresses from this computer.',
 DNS:'Compare the system lookup with direct A and AAAA queries to the selected DNS servers.',
 Ping:'Send ICMP echo requests to one host and measure round-trip time and jitter.',
 TCP:'Open a TCP connection to the specified host and port and measure connection time.',
 Web:'Check one HTTP or HTTPS endpoint and inspect its response status and timing.',
 Speed:'Measure download and upload throughput separately. Upload sends generated test data to the configured POST endpoint.',
 Connections:'Monitor local TCP sockets, their process IDs, and Windows-reported connection direction.',
 Traceroute:'Trace a route to one host. Compare response times, jitter, and unanswered probes at each hop.',
 'Wi-Fi':'Read a snapshot of wireless adapter association and signal.',
 DHCP:'Read Windows adapter and DHCP lease details, including the DHCP server and lease times when available.',
 Subnet:'Enter an IPv4 or IPv6 prefix to calculate its network, address range, mask, and size.',
 'Game Ping':'Compare regional HTTPS latency or test a publisher host directly with ICMP.',
 'Website check':'Find where a website connection starts failing using gateway, DNS, TCP and web checks.',
 'Incident timeline':'Track gateway, DNS and website status changes without a bandwidth test.',
 'Network health':'Review link speed, gateway responses and external connectivity. Monitoring is optional and never changes adapter settings.',
 'Run history':'Save named runs locally and compare two baselines side by side.',
 Settings:'Edit targets and timeouts, restore detected settings, and save or load a suite profile.'
};
const api=request;
/** Rank resolver addresses by the mean elapsed time of answered queries across the supplied samples. */
function rankedResolvers(samples){
 const times=new Map();
 for(const sample of samples)for(const row of sample.details.comparisons||[]){
  const answers=(row.queries||[]).filter(q=>q.outcome==='ANSWER'&&Number.isFinite(q.elapsed_ms));
  if(answers.length)times.set(row.resolver,[...(times.get(row.resolver)||[]),...answers.map(q=>q.elapsed_ms)]);
 }
 return [...times].map(([ip,values])=>({ip,ms:mean(values)})).sort((a,b)=>a.ms-b.ms||a.ip.localeCompare(b.ip)).slice(0,5);
}
/** Show system DNS timing and ranked comparison results, optionally in a compact dashboard panel. */
function Comparison({samples,profile,compact=false}){
 const rows=rankedResolvers(samples);
 const system=mean(samples.map(r=>r.details.system).filter(r=>r?.outcome==='ANSWER').map(r=>r.elapsed_ms));
 return <div>{!compact&&<b>Top 5 DNS resolvers</b>}{rows.length?<table><tbody>{rows.map(({ip,ms},i)=><tr key={ip}><td>{i+1}</td><td>{profile?.providers?.[ip]||ip}{!compact&&profile?.providers?.[ip]&&' · '+ip}{profile?.resolvers?.includes(ip)&&' (configured)'}</td><td>{fmt(ms)} ms</td></tr>)}</tbody></table>:<p>{samples.length?'No comparison resolver returned an address.':'Awaiting DNS measurements'}</p>}{!compact&&<p>System lookup · {fmt(system)} ms</p>}</div>
}
/** Render the interface inventory from the latest adapter result. */
function AdapterList({result}){
 const rows=result?.samples.at(-1)?.details.adapters||[];
 return <section><h3>Network adapters</h3>{rows.length?<table><thead><tr><th>Adapter</th><th>Status</th><th>Local addresses</th></tr></thead><tbody>{rows.map(r=><tr key={r.name}><td>{r.name}</td><td>{r.status}</td><td>{r.addresses.join(', ')||'—'}</td></tr>)}</tbody></table>:<p>{result?'No adapters reported.':'Awaiting interface inventory'}</p>}</section>
}
/** Render the small inline icon for a dashboard workflow or device. */
function Glyph({name}){
 const paths={device:'M3 4h18v13H3z M8 21h8 M12 17v4',router:'M3 13h18v7H3z M6 13V5 M18 13V5 M7 17h1 M11 17h1',globe:'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0 M2 12h20 M12 2c6 5 6 15 0 20-6-5-6-15 0-20',pulse:'M2 12h5l3-8 4 16 3-8h5',link:'M9 15l6-6 M8 17l-1 1a4 4 0 0 1-6-6l4-4a4 4 0 0 1 6 0 M16 7l1-1a4 4 0 0 1 6 6l-4 4a4 4 0 0 1-6 0',layers:'M2 8l10-5 10 5-10 5z M2 12l10 5 10-5 M2 16l10 5 10-5'};
 return <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round"><path d={paths[name]}/></svg>
}
const navigationIcons={About:Info,Stability:Activity,Bufferbloat:Gauge,Trends:History,Overview:LayoutDashboard,'Network health':Activity,'Website check':Globe,'Game Ping':Gamepad2,'Run history':History,Interfaces:Network,Ping:Radio,DNS:Server,TCP:Cable,Web:ShieldCheck,Speed:Gauge,Traceroute:Route,Connections:Plug,'Wi-Fi':Wifi,DHCP:ListTree,Subnet:Calculator,Settings};
/** Render grouped page navigation, its compact selector, and the detected connection details. */
function Sidebar({page,nav,profile,policy,onToggle}){
 const [pending,P]=useState([]);
 const [overrides,O]=useState({});
 /** Optimistically collapse or expand a group until its save callback completes. */
 async function toggle(group,collapsed){
  O(old=>({...old,[group]:collapsed}));
  P(old=>[...old,group]);
  try{await onToggle(group,collapsed)}
  finally{P(old=>old.filter(item=>item!==group));O(old=>{const copy={...old};delete copy[group];return copy})}
 }
 return <aside><div className="brand"><Activity size={28}/> Signal</div><select className="mobile-nav" aria-label="Diagnostic page" value={page} onChange={e=>nav(e.target.value)}>{groups.map(([group,pages])=><optgroup key={group} label={group}>{pages.map(n=><option key={n} value={n}>{n==='Overview'?'Dashboard':n}</option>)}</optgroup>)}</select><nav className="categories" aria-label="Diagnostic tools">
 {groups.map(([group,pages],i)=>{
  const collapsed=overrides[group]??(policy?.collapsed_groups||[]).includes(group);
  return <div className="navgroup" key={group}>
   <button type="button" className={'category-toggle'+(pages.includes(page)?' active-category':'')} aria-expanded={!collapsed}
    aria-controls={'nav-category-'+i} disabled={!policy} aria-disabled={pending.includes(group)||undefined}
    onClick={()=>{if(!pending.includes(group))toggle(group,!collapsed)}}><span>{group}</span><span className="category-chevron" aria-hidden="true"/></button>
   <div className="category-pages" id={'nav-category-'+i} hidden={collapsed}>{pages.map(name=><button type="button" className={'nav '+(page===name?'sel':'')} aria-current={page===name?'page':undefined} key={name} onClick={()=>nav(name)}>{React.createElement(navigationIcons[name],{size:16})}{name==='Overview'?'Dashboard':name}</button>)}</div>
  </div>
 })}
 </nav><div className="network"><em/> {profile?.adapter||'Local network'}<small>{profile?.local_ip||(profile?'No local IP detected':'Detecting adapter')}</small></div></aside>
}
/** Own the active page, test settings, live jobs, session results, and reports for one dashboard. */
function App(){
 const [probeCity,setProbeCity]=useState("");
 const [page,nav]=useState('Overview'),[profile,P]=useState(null),[config,C]=useState({}),[results,R]=useState({}),[busy,B]=useState({}),[error,E]=useState(''),[selected,S]=useState(names),[trend,T]=useState('Probe map');const [kind,K]=useState('Line');
 const [policy,setPolicy]=useState(null);
 const [policyBusy,setPolicyBusy]=useState(false);
 const [evidence,setEvidence]=useState({});
 /** Keep the most recent timestamped evidence from a tool under its report label. */
 function record(name,data){setEvidence(old=>({...old,[name]:{time:new Date().toISOString(),data}}))}
 const display=useDisplay(),stability=useStability(record);
 const [speedPaused,setSpeedPaused]=useState(false),[paused,pause]=useState(false),[bytes,countBytes]=useState(0);
 /** Add measured transfer payload and available upload calibration bytes to the session counter. */
 function traffic(d){countBytes(n=>n+(d.download_bytes||0)+(d.upload_bytes||0)+2*(d.upload_calibration_bytes||0))}
 /** Return drop handlers for swapping two dashboard panels through display preferences. */
 function widget(name){
  return {onDragOver:e=>e.preventDefault(),onDrop:e=>{e.preventDefault();display.swap(e.dataTransfer.getData('text/plain'),name)}};
 }
 /** Return drag handlers that identify the dashboard panel being moved. */
 function handle(name){
  return {draggable:true,onDragStart:e=>e.dataTransfer.setData('text/plain',name)};
 }
 const monitor=useHealth(profile);
 const health=assess(monitor.link,results);
 const [tray,setTray]=useState(false),[overlay,setOverlay]=useState(false);
 const status=useRef(null);
 status.current={overlay,testing:stability.running,link:monitor.link,rows:stability.rows,ping:results.Ping};
 useEffect(()=>{
  if(!tray)return;
  let closed=false,timer;
  /** Publish the latest monitoring snapshot to the tray helper and schedule the next update while open. */
  async function sync(){
   const {link,rows,ping}=status.current;
   const latestStats=status.current.testing||!ping;
   const values=summary(latestStats?rows:ping.points);
   if(!latestStats){
    const d=ping.samples.at(-1)?.details;
    values.Loss=d?.packets_sent?100*(1-d.replies_with_timing/d.packets_sent):null;
   }
   const latest=latestStats?rows.at(-1)?.value:ping?.avg;
   const lastEvent=link?.events?.[0];
   const alert=lastEvent&&Date.now()-Date.parse(lastEvent[0])<35000?lastEvent[1]:'';
   try{
    await api('/widget',{enabled:true,overlay:status.current.overlay,ping:fmt(latest)+' ms',jitter:fmt(values.Jitter)+' ms',loss:fmt(values.Loss)+'%',health:link?.state||'Idle',alert});
    if(!closed)timer=setTimeout(sync,1500);
   }catch(e){if(!closed){E(e.message);setTray(false)}}
  }
  sync();
  return ()=>{closed=true;clearTimeout(timer);api('/widget',{enabled:false}).catch(()=>{})}
 },[tray]);
 const healthReport={...health,link:monitor.link&&{...monitor.link,events:undefined}};
 const survey=useSurvey(policy?.accepted,record);
 const nearby=useRef(null);
 /** Reuse an in-flight or resolved nearby benchmark selection. Drop the cached promise if lookup fails. */
 function speedServer(){
  if(!nearby.current){
   const pending=api('/nearby-server',{});
   nearby.current=pending;
   pending.catch(()=>{if(nearby.current===pending)nearby.current=null});
  }
  return nearby.current;
 }
 const jobs=useRef({}),suite=useRef(null);const [suiteMode,setSuiteMode]=useState(null),[printing,setPrinting]=useState(false);const [loading,L]=useState(false);
 /** Refresh OS defaults, reset the nearby selection, and populate editable test settings. */
 async function detect(){L(true);try{const p=await api('/profile');nearby.current=null;P(p);C({ping_mode:"speed",speed_mode:"nearby",...p.options,dns_servers:p.options.dns_servers.join(', ')});E('');}catch(e){E(e.message)}finally{L(false)}}
 useEffect(()=>{detect();api("/policy").then(setPolicy).catch(e=>E(e.message));const t=setInterval(()=>api('/alive').catch(()=>E('Local service disconnected. Reopen the launcher.')),45000);return()=>clearInterval(t)},[]);
 /** Update one test setting and select custom targeting when a host or throughput URL is edited. */
 function edit(key,val){C(old=>({...old,...(key==="dns"&&val!==old.dns?{dns_servers:""}:{}),...(key==="ping"?{ping_mode:"custom"}:{}),...(["speed_url","upload_url"].includes(key)?{speed_mode:"custom"}:{}),[key]:val}))}
 /** Render editable fields for the explicit list of setting keys using the current configuration. */
 function editor(keys){return <div className="form">{keys.filter(k=>k!=="ping"||config.ping_mode!=="speed").map(k=><label key={k}>{labels[k]}<input value={config[k]??''} onChange={e=>edit(k,e.target.value)}/></label>)}</div>}
 /** Mark one test job as stopping and abort its browser request. Backend work can finish under its timeout. */
 function stop(name){if(jobs.current[name]){jobs.current[name].stop=true;jobs.current[name].controller.abort();B(old=>({...old,[name]:'Stopping'}))}}
 const liveSpeed=busy.Speed==='Live sample'&&!suiteMode;
 const activity=suiteMode==='live'?(paused?'Paused':'Live'):
  liveSpeed?(speedPaused?'Paused':'Live'):
  stability.running?(stability.paused?'Paused':'Live'):
  suiteMode?'Testing':monitor.watch?'Monitoring':'';
 useEffect(()=>{
  const section=page==='Overview'?'Dashboard':titles[page]||page;
  const label=['Signal',section,activity].filter(Boolean).join('  ·  ');
  document.title=label+(native?' | '+display.prefs.theme:'');
 },[page,activity,display.prefs.theme]);
 const suiteRunning=!!suiteMode;
 /**
  * Run a named core test and publish each result to session state.
  * Quick or live mode requests one sample at a time. A repeating job adds to bounded history and can pause.
  * Returns the resulting status when the job completes normally.
  */
 async function run(name,{quick=false,live=false,repeat=false}={}){
  if(!policy?.accepted){E('Accept the application notice before running diagnostics.');return}
  if(jobs.current[name]||!profile||loading)return;
  const job={stop:false,controller:new AbortController()};
  jobs.current[name]=job;B(old=>({...old,[name]:live?'Live sample':'Sampling'}));E('');
  const options={...config,tcp_port:Number(config.tcp_port),timeout:Number(config.timeout),dns_servers:config.dns_servers.split(/[,\s]+/).filter(Boolean)};
  const started=performance.now(),samples=[],snapshot=quick||live||name==='Speed'||name==='Interfaces';
  try{
   do{
    let selectedServer=null;
    const followSpeed=name==='Ping'&&config.ping_mode==='speed';
    if((name==='Speed'||followSpeed)&&config.speed_mode==='nearby'){
     selectedServer=await speedServer();
     if(job.stop)return;
     options.speed_url=selectedServer.speed_url;
     options.upload_url=selectedServer.upload_url;
     options.parallel_download=true;
    }
    if(followSpeed){
     const url=options.speed_url.trim();
     options.ping=new URL(url.includes('://')?url:'https://'+url).hostname.replace(/^\[|\]$/g,'');
    }
    const result=await api('/sample',{name,options,mode:quick||live?'quick':'detailed'},job.controller.signal);
    if(job.stop)return;
    if(name==="Speed")traffic(result.details);
    if(selectedServer)result.details.selected_server=selectedServer;
    if(repeat)samples.length=0;
    samples.push({...result,at:Date.now()});
    const latest=[...samples];
    const points=latest.filter(r=>Number.isFinite(metric(r))).map(r=>({at:r.at,value:metric(r),target:r.target,status:r.status}));
    const status=latest.every(r=>r.status==='PASS')?'PASS':latest.every(r=>r.status==='FAIL')?'FAIL':'INCONCLUSIVE';
    const seconds=(performance.now()-started)/1000;
    const upload=result.details.upload_mbps;
    const uploadPoints=Number.isFinite(upload)?[{at:latest.at(-1).at,value:upload,target:result.details.upload_target,status:result.details.upload_status}]:[];
    R(old=>({...old,[name]:{uploadPoints:live?[...(old[name]?.uploadPoints||[]),...uploadPoints].slice(-1800):uploadPoints,samples:latest,avg:mean(points.map(p=>p.value)),status,seconds,time:new Date(latest.at(-1).at).toISOString(),points:live?[...(old[name]?.points||[]),...points].slice(-1800):points}}));
    if(repeat){do{await sleep(800)}while(job.paused&&!job.stop);continue}
    if(snapshot||(samples.length>=2&&seconds>=5))return status;
    await sleep(1000);
   }while(!job.stop);

  }catch(e){if(!job.stop)E(name+' · '+e.message)}
  finally{if(repeat)setSpeedPaused(false);delete jobs.current[name];B(old=>({...old,[name]:null}))}
 }
 /**
  * Schedule an ordered, one-pass, or live suite without overlapping an existing suite.
  * Ordered mode stops on a non-pass. Quick and live modes share two workers.
  */
 async function runSuite(steps,mode='quick'){
  if(suite.current||!policy?.accepted||Object.keys(jobs.current).length)return;
  if(trend==='Probe map')T('Throughput');
  const job={controller:new AbortController()};suite.current=job;setSuiteMode(mode);
  const {signal}=job.controller;
  try{
   if(mode==='ordered'){
    for(const name of steps){
     if(signal.aborted)break;
     if(await run(name)!=='PASS'&&!signal.aborted){E('Profile stopped at '+name);break}
    }
   }else{
    const live=mode==='live';
    if(live)R({});
    const pending=['DNS','Speed','Ping','TCP','Web','Interfaces']
     .filter(name=>steps.includes(name)).map(name=>({name,due:0}));
    /** Sleep for a scheduler interval, resolving early if the suite is aborted. */
    function wait(ms){
     return new Promise(resolve=>{
      /** Remove the timer and abort listener, then resolve the scheduler's wait. */
      function done(){clearTimeout(timer);signal.removeEventListener('abort',done);resolve()}
      const timer=setTimeout(done,ms);
      signal.addEventListener('abort',done,{once:true});
     });
    }
    /** Wait for eligible tests and reschedule live samples until the suite stops. */
    async function worker(){
     while(!signal.aborted&&pending.length){
      if(job.paused){await wait(200);continue}
      pending.sort((a,b)=>a.due-b.due);
      const delay=pending[0].due-performance.now();
      if(delay>0){await wait(Math.min(delay,250));continue}
      const task=pending.shift();
      await run(task.name,{quick:true,live});
      if(live&&task.name!=='Interfaces'){
       task.due=performance.now()+800;
       pending.push(task);
      }
     }
    }
    await Promise.all([worker(),worker()]);
   }
  }finally{suite.current=null;pause(false);setSuiteMode(null)}
 }
 /** Abort the suite scheduler and signal all running core jobs to stop. */
 function stopSuite(){suite.current?.controller.abort();names.forEach(stop)}
 const clearDialog=useRef(null),pendingClear=useRef(null);
 const [forget,setForget]=useState(false),[clearError,setClearError]=useState('');
 const [mapRevision,setMapRevision]=useState(0);
 const hasCurrent=!!(stability.rows.length||stability.running||monitor.watch||monitor.busy||(monitor.link&&monitor.link.state!=='Not checked')||Object.keys(results).length||Object.keys(evidence).length||survey.rows.length);
 /** Persist the clear-results confirmation preference and hold busy state until the request completes. */
 async function skipWarnings(enabled){
  setPolicyBusy(true);
  try{setPolicy(await api('/clear-preference',{enabled}))}
  finally{setPolicyBusy(false)}
 }
 /** Stop running UI jobs, discard transient results, and optionally resume the requested action. */
 function clearCurrent(action,source){
  stopSuite();stability.reset();survey.clear();monitor.reset();nearby.current=null;
  R({});setEvidence({});E('');setProbeCity('');
  if(source==='map')setMapRevision(v=>v+1);
  action?.(true);
 }
 /** Run immediately if there is nothing to replace or confirmation is disabled. Otherwise open the clear dialog. */
 function restart(action,replace=hasCurrent,source=''){
  if(!replace){action?.(false);return}
  if(policy?.skip_clear){clearCurrent(action,source);return}
  pendingClear.current={action,source};
  setForget(false);setClearError('');
  clearDialog.current.showModal();
 }
 /** Apply the checkbox preference, close the dialog, and carry out the pending clear or rerun action. */
 async function confirmClear(){
  const next=pendingClear.current;
  if(!next||policyBusy)return;
  if(forget){
   try{await skipWarnings(true)}catch(e){setClearError(e.message);return}
  }
  if(next!==pendingClear.current)return;
  pendingClear.current=null;clearDialog.current.close();
  clearCurrent(next.action,next.source);
 }
 const clearButton=<button className="clear-current" disabled={!hasCurrent||policyBusy} onClick={()=>restart(null)}>Clear results</button>;
 /** Render the printable report before opening the browser print dialog, then remove the print view. */
 function printReport(){
  flushSync(()=>setPrinting(true));
  try{window.print()}finally{setPrinting(false)}
 }
 /** Export the session as TXT or JSON using the current privacy preference and the available save workflow. */
 async function save(type){const safe={footer,responsibility:'Obtain explicit owner authorization before testing.',redaction:'Only test summaries and public region names',checks:Object.entries(results).map(([test,r])=>({test,status:r.status,average:r.avg,unit:units[test],upload:r.samples.at(-1)?.details?.upload_mbps})),stability:summary(stability.rows),health:health.score,load:evidence.Bufferbloat?.data?.details?.load?.grade,regions:survey.rows.map(r=>({city:r.city,protocol:r.protocol,median:r.median}))};
 const textSummary=['Signal Diagnostics',footer,...safe.checks.map(c=>c.test+' · '+c.status+' · '+fmt(c.average)+' '+c.unit),...safe.regions.map(c=>c.city+' · '+fmt(c.median)+' ms '+(c.protocol||'')),...Object.entries(safe.stability).filter(([,v])=>Number.isFinite(v)).map(([k,v])=>k+' · '+fmt(v)),safe.load?'Load grade '+safe.load:''].join('\n');
 const data=display.prefs.redact?(type==='txt'?textSummary:JSON.stringify(safe,null,2)):type==='json'?JSON.stringify({mode:'Live',footer,health:healthReport,responsibility:'The user is solely responsible for obtaining explicit owner authorization.',results,tools:evidence},null,2):Object.entries(results).map(([n,r])=>n+' · '+r.status+'\nAverage: '+fmt(r.avg)+' '+units[n]+' over '+r.samples.length+' samples\n'+r.samples.map(s=>s.target+' · '+s.message+'\n'+JSON.stringify(s.details,null,2)).join('\n')).join('\n\n');const blob=new Blob([type==='txt'&&!display.prefs.redact?data+'\n'+JSON.stringify(evidence,null,2)+'\n'+footer:data]);if(native&&window.showSaveFilePicker){try{const handle=await window.showSaveFilePicker({suggestedName:'network-report.'+type});const writer=await handle.createWritable();await writer.write(blob);await writer.close()}catch(e){if(e.name!=='AbortError')E(e.message)}return}const url=URL.createObjectURL(blob);const a=document.createElement('a');a.href=url;a.download='network-report.'+type;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}
 const active=Object.values(busy).filter(Boolean).length, entries=Object.values(results),pass=entries.filter(r=>r.status==='PASS').length,fail=entries.filter(r=>r.status==='FAIL').length;
 const series=names.map((name,i)=>({name,color:['#a1dbc8','#d1b5fe','#91ccfa','#f3c597','#f5a9bb','#c8df88'][i],unit:units[name],points:results[name]?.points||[]})).filter(s=>!['Interfaces','DNS'].includes(s.name));
 /** Render a stop or run button for one named core test using its busy state. */
 const button=n=><button disabled={!profile||loading||busy[n]==='Stopping'||(suiteRunning&&!busy[n])} onClick={()=>busy[n]?stop(n):restart(()=>run(n),!!results[n])}>{busy[n]?'Stop · '+busy[n]:'Run test'}</button>;
 const reportDialog=useRef(null);
 const dashboardReport=entries.length?{mode:'Live',footer,health:healthReport,context:{adapter:profile?.adapter,local_ip:profile?.local_ip,gateway:profile?.gateway,dns_servers:profile?.resolvers,...profile?.windows_context},results:Object.fromEntries(Object.entries(results).map(([name,r])=>[name,{...r,unit:units[name]}])),tools:evidence}:null;
 const transfers=[{name:'Download',unit:'Mbps',color:'#8aded0',points:results.Speed?.points||[]},
  {name:'Upload',unit:'Mbps',color:'#bca9fa',points:results.Speed?.uploadPoints||[]}];
 const latency=series.filter(s=>s.name!=='Speed');
 const plotted=trend==='Throughput'?transfers:trend==='Combined'?[...latency,...transfers]:latency.filter(s=>s.name===trend);
 const details=results[page],total=entries.length||1;
 /** Save one sidebar group's collapsed state and update the local representation. */
 async function toggleCategory(group,collapsed){
  try{
   await api('/sidebar',{group,collapsed});
   setPolicy(old=>({...old,collapsed_groups:[...(old.collapsed_groups||[]).filter(name=>name!==group),...(collapsed?[group]:[])]}));
  }catch(e){E('Could not save sidebar preference. '+e.message)}
 }
 return <div className="shell"><Palette nav={nav}/><Sidebar page={page} nav={nav} profile={profile} policy={policy} onToggle={toggleCategory}/><dialog ref={clearDialog} className="clear-dialog" aria-labelledby="clear-title" aria-describedby="clear-desc" onCancel={e=>{if(policyBusy)e.preventDefault();else pendingClear.current=null}}>
 <h2 id="clear-title">Clear current test results?</h2>
 <p id="clear-desc">All previous results in this session will be lost and active tests will stop. Do you wish to proceed?</p>
 <p>Saved runs and exported reports will be kept.</p>
 <label className="choice"><input type="checkbox" checked={forget} disabled={policyBusy} onChange={e=>setForget(e.target.checked)}/> Don’t show this again</label>
 {clearError&&<p role="alert">{clearError}</p>}
 <div className="actions"><button autoFocus disabled={policyBusy} onClick={()=>{pendingClear.current=null;clearDialog.current.close()}}>Cancel</button><button className="confirm-clear" disabled={policyBusy} onClick={confirmClear}>Proceed</button></div>
 </dialog><main className={page==='Overview'?'console-overview':undefined}><header><div><small>{native||profile?.app_window?'DESKTOP':'BROWSER'}</small>{page==='Overview'&&<button className="health-chip" onClick={()=>nav('Network health')}>Health {health.score!=null?health.score+'/100':'↗'}{monitor.link?.rate?' · '+monitor.link.rate+' Mbps':''}{monitor.watch?' · Live':''}{health.findings.length?' · '+health.findings.length+(health.findings.length===1?' finding':' findings'):''}</button>}<h1>{titles[page]||page}</h1></div> {page==='Overview'?<div className="actions">{suiteMode==='live'&&<button onClick={()=>{if(suite.current){suite.current.paused=!paused;pause(!paused)}}}>{paused?'Resume':'Pause'}</button>}{clearButton}<button className="primary" disabled={!!active||suiteRunning||!profile||loading||!policy?.accepted} onClick={()=>restart(()=>runSuite(names))}>Run diagnostics</button>{suiteRunning?<button onClick={stopSuite}>{suiteMode==='live'?'Stop live tests':'Stop suite'}</button>:<button disabled={!!active||!profile||loading||!policy?.accepted} onClick={()=>restart(()=>runSuite(names,'live'))}>Run live tests</button>}</div>:names.includes(page)?<div className="actions">{button(page)}{page==='Speed'&&!suiteRunning&&busy.Speed==='Live sample'&&<button onClick={()=>{if(jobs.current.Speed){jobs.current.Speed.paused=!speedPaused;setSpeedPaused(!speedPaused)}}}>{speedPaused?'Resume':'Pause'}</button>}{page==='Speed'&&!busy.Speed&&<button disabled={!policy?.accepted||loading||!profile||suiteRunning} onClick={()=>restart(()=>run('Speed',{live:true,repeat:true}),!!results.Speed)}>Run live speed</button>}</div>:null}</header>{page!=='Overview'&&page!=='About'&&<p className="overview-note">{descriptions[page]}</p>}{error&&<p role="alert">{error}</p>}
 {page==='Overview'&&<div className="overview-grid">
  <section {...widget("History")} className="history-panel">
   <div className="panel-heading"><h2 {...handle("History")}>Measurement history</h2><div className="actions"><select aria-label="Series" value={trend} onChange={e=>T(e.target.value)}>{['Probe map','Throughput','Combined',...latency.map(s=>s.name)].map(n=><option key={n}>{n}</option>)}</select><select hidden={trend==="Probe map"} aria-label="Chart type" value={kind} onChange={e=>K(e.target.value)}>{['Line','Area','Bars'].map(n=><option key={n}>{n}</option>)}</select></div></div>
   {trend==='Probe map'?<ProbeMap compact {...survey} select={city=>{setProbeCity(city||'');nav('Game Ping')}}/>:plotted.some(s=>s.points.length)?<><Graph live={suiteMode==='live'} key={trend} series={plotted} type={kind}/><div className="keys">{plotted.map(s=><span style={{color:s.color}} key={s.name}>{s.name}</span>)}</div></>:<div className="route-preview"><div className="route-nodes">{[['device','This computer',profile?.local_ip],['router','Gateway',profile?.gateway],['globe','Speed endpoint',(()=>{try{return config.speed_mode==='nearby'?'Nearby · automatic':new URL(config.speed_url).hostname}catch{return ''}})()]].map(([icon,label,value])=><div key={label}><span className="route-icon"><Glyph name={icon}/></span><b>{label}</b><small>{value||'Unavailable'}</small></div>)}</div><p>{active?'Waiting for the first measurement…':entries.length?'No measurements for this series.':'Run diagnostics to plot the first measurements.'}</p></div>}
  </section>
  <section {...widget("Speed")} className="transfer-panel"><div className="panel-heading"><h2 {...handle("Speed")}>Speed test</h2><button className="open-tool" aria-label="Open speed test" onClick={()=>nav('Speed')}>↗</button></div>
   {transfers.map((s,i)=><div className={'transfer-meter meter-'+i} key={s.name}><span className="direction">{i?'↑':'↓'}</span><div><span>{s.name}</span><strong>{fmt(i?results.Speed?.samples.at(-1)?.details.upload_mbps:results.Speed?.avg)} <small>Mbps</small></strong></div></div>)}
   <small>{results.Speed?.samples.at(-1)?.details.selected_server?.server||results.Speed?.samples.at(-1)?.target||(config.speed_mode==='nearby'?'Nearby server':config.speed_url?.split('/').slice(0,3).join('/'))} · {results.Speed?.samples.at(-1)?.details.download_connections_requested===4||(!results.Speed&&config.speed_mode==='nearby')?'Parallel download':'Single connection'}</small>
  </section>
  <section {...widget("Reachability")} className="reach-panel"><div className="panel-heading"><h2 {...handle("Reachability")}>Reachability</h2><small>{entries.length?pass+' passed · '+fail+' failed · '+(entries.length-pass-fail)+' unclear':'No checks run'}</small></div>
   {latency.map(s=><button className="reach-row" key={s.name} onClick={()=>nav(s.name)}><span className="reach-icon" style={{color:s.color}}><Glyph name={{Ping:'pulse',TCP:'link',Web:'globe'}[s.name]}/></span><span><b>{titles[s.name]}</b><small>{suiteMode==='live'?'Live · '+(results[s.name]?.status||'Waiting'):busy[s.name]||results[s.name]?.status||'Ready'}</small></span>{s.points.length>0&&<Graph mini live={suiteMode==='live'} series={[s]} type={kind}/>}<strong>{fmt(results[s.name]?.avg)} <small>ms</small></strong></button>)}
  </section>
  <section {...widget("DNS")} className="resolver-panel"><div className="panel-heading"><h2 {...handle("DNS")}>Top DNS resolvers</h2><button className="open-tool" aria-label="Open DNS comparison" onClick={()=>nav('DNS')}>↗</button></div>
   {results.DNS?<Comparison compact samples={results.DNS.samples} profile={profile}/>:<div className="resolver-idle"><Glyph name="layers"/><p>Run a DNS comparison to rank your resolvers by response time.</p><button onClick={()=>nav('DNS')}>Open comparison</button></div>}
  </section>
 </div>}
 {policy&&!policy.accepted&&<section role="region" aria-label="Authorized use notice"><h3>Authorized use</h3><p>{policy.notice}</p><button onClick={()=>api('/accept',{version:policy.version}).then(setPolicy).catch(e=>E(e.message))}>Accept and continue</button></section>}
 {page==='About'&&<About notice={policy?.notice} appWindow={profile?.app_window}/>}
 {page==='Website check'&&<Guided restart={(fn,has)=>restart(fn,has||!!evidence["Website check"]||!!evidence["Incident timeline"])} profile={profile} policy={policy} record={record}/>}
 {page==='Game Ping'&&<><RegionPing restart={restart} survey={survey} initialCity={probeCity} policy={policy} record={record}/><details><summary>Direct ICMP tests</summary><GamePing key={mapRevision} restart={(fn,has)=>restart(fn,has||!!evidence["Game Ping"])} locating={survey.active==='Locating…'} origin={survey.origin} policy={policy} record={record}/></details></>}
 {page==='Stability'&&<Stability test={stability} restart={restart} defaultHost={profile?.gateway} enabled={policy?.accepted&&!busy.Ping}/>}
 {page==='Bufferbloat'&&<LoadPanel restart={restart} previous={evidence.Bufferbloat?.data} enabled={policy?.accepted&&profile&&!busy.Speed} record={record} onBytes={traffic} resolve={async()=>{const endpoints=config.speed_mode==='nearby'?await speedServer():config;return {speed_url:endpoints.speed_url,upload_url:endpoints.upload_url,timeout:15,parallel_download:true}}}/>}
 {page==='Trends'&&<Trends/>}

 {page==='Network health'&&<HealthPanel results={results} bufferbloat={evidence.Bufferbloat?.data?.details} stability={{...summary(stability.rows),target:stability.rows[0]?.target,count:stability.rows.filter(row=>!row.error).length}} monitor={monitor} analysis={health} enabled={!!policy?.accepted}/>}
 {page==='Run history'&&<RunHistory report={dashboardReport}/>}
 {page==='Overview'&&dashboardReport&&<dialog ref={reportDialog}><button onClick={()=>reportDialog.current.close()}>Close</button><ShareReport report={dashboardReport}/></dialog>}
 {page==='Connections'&&<Bandwidth enabled={policy?.accepted}/>}
 {tools.includes(page)&&<Tools restart={(fn,has)=>restart(fn,has||!!evidence[page])} record={record} key={page} page={page} api={api} initialHost={config.ping}/>}
 {page==='Settings'&&<section><div className="row"><h3>Current test results</h3>{clearButton}</div>
 <p>Clear session measurements, graphs and map results. Saved runs and exports are kept.</p>
 <label className="choice"><input type="checkbox" checked={!policy?.skip_clear} disabled={!policy||policyBusy} onChange={e=>skipWarnings(!e.target.checked).catch(err=>E(err.message))}/> Ask before clearing results or rerunning tests</label></section>}
 {page==='Speed'&&results.Speed&&<section><h3>Transfer summary</h3><div className="health-grid">{transfers.map(s=>{const values=s.points.map(p=>p.value);return <div key={s.name}><small>{s.name} · {values.length} measured samples</small><h3>{fmt(mean(values))} Mbps mean</h3><small>Peak sample · {fmt(values.length?Math.max(...values):null)} Mbps</small></div>})}</div><p>Current link · {monitor.link?.rate||'Unknown'} Mbps · {monitor.link?.adapter}. Payload total this session · {(bytes/1048576).toFixed(2)} MiB, excluding overhead and incomplete transfers.</p></section>}
 {page==='Settings'&&<><Display display={display}/><section><h3>Windows tray</h3>
 <label className="choice"><input type="checkbox" disabled={!policy?.accepted} checked={tray} onChange={e=>setTray(e.target.checked)}/> Show tray status and network change alerts</label>
 <label className="choice"><input type="checkbox" disabled={!tray} checked={overlay} onChange={e=>setOverlay(e.target.checked)}/> Floating gaming overlay</label>
 <p>Start Stability or Network health monitoring, then minimize Signal. Double-click the tray icon to toggle the overlay. Exit Signal to end monitoring.</p></section></>}
 {page==='Settings'&&<section><div className="row"><h3>Custom targets</h3><button disabled={loading||!!active} onClick={detect}>Restore detected targets</button></div>{editor(Object.keys(labels))}<h3>Custom suite profile</h3><button onClick={()=>{const a=document.createElement('a');const url=URL.createObjectURL(new Blob([JSON.stringify({config,selected},null,2)]));a.href=url;a.download='network-profile.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}}>Save profile</button><label>Load profile<input type="file" accept=".json" onChange={async e=>{try{const p=JSON.parse(await e.target.files[0].text());if(!Array.isArray(p.selected)||!p.selected.every(n=>names.includes(n))||!Object.keys(labels).filter(k=>k!=='upload_url').every(k=>['string','number'].includes(typeof p.config?.[k]))||typeof p.config.dns_servers!=='string')throw Error('Invalid profile');C({ping_mode:p.config.speed_mode==="nearby"&&p.config.ping===profile?.options.ping?"speed":"custom",...p.config,upload_url:typeof p.config.upload_url==='string'?p.config.upload_url:''});S(p.selected)}catch(err){E(err.message)}}}/></label><h3>Ordered suite</h3><p>{selected.join(' → ')||'Select a step'}</p><button disabled={!!active||suiteRunning||!selected.length} onClick={()=>restart(()=>runSuite(selected,'ordered'))}>Run profile in order</button>{names.map(n=><label className="choice" key={n}><input type="checkbox" checked={selected.includes(n)} onChange={()=>S(selected.includes(n)?selected.filter(x=>x!==n):[...selected,n])}/>{n}</label>)}<p>Log file · {profile?.log}</p></section>}
 {names.includes(page)&&<><section><h3>Test configuration</h3>{page==='Speed'&&<label>Server selection<select value={config.speed_mode||'custom'} onChange={e=>edit('speed_mode',e.target.value)}><option value="nearby">Nearby · lowest latency</option><option value="custom">Custom endpoints</option></select></label>}{page==='Ping'&&<label>Ping target<select value={config.ping_mode||'custom'} onChange={e=>edit('ping_mode',e.target.value)}><option value="speed">Same server as Speed</option><option value="custom">Custom host</option></select></label>}
 {editor([...((page==='Speed'&&config.speed_mode==='nearby')||(page==='Ping'&&config.ping_mode==='speed')?[]:fields[page]),'timeout'])}
 {page==='Ping'&&details&&<p>Last ICMP target · {details.samples.at(-1).target}</p>}{page==='DNS'&&<p>{Object.values(profile?.providers||{}).join(' · ')}<br/>Configured DNS · {profile?.resolvers.join(', ')||'System lookup'}<br/>Editing the domain clears the comparison list. Add resolver IPs only if you want them to receive queries for this domain.</p>}</section>{page==='Interfaces'?<AdapterList result={details}/>:page==='DNS'?<section><Comparison samples={details?.samples||[]} profile={profile}/></section>:<section><div className="row"><h3>Average measurement</h3><select aria-label="Chart type" value={kind} onChange={e=>K(e.target.value)}>{["Line","Area","Bars"].map(n=><option key={n}>{n}</option>)}</select></div><strong>{page==='Speed'?'↓ ':''}{fmt(details?.avg)} {page==='Speed'&&<>↑ {fmt(details?.samples.at(-1)?.details.upload_mbps)}</>} <small>{units[page]}</small></strong><Graph live={suiteMode==='live'||busy[page]==='Live sample'} key={page} series={page==='Speed'?transfers:series.filter(s=>s.name===page)} type={kind}/><p>{details?details.samples.length+' samples · '+fmt(details.seconds)+' seconds · '+details.status:busy[page]||'Awaiting first run'}</p></section>}{page==='Speed'&&details&&<section><h3>Measurement server</h3><dl className="resultFields">{Object.entries({'ISP':details.samples.at(-1).details.selected_server?.isp,'Server operator':details.samples.at(-1).details.selected_server?.server,'City':details.samples.at(-1).details.selected_server?.city,'Selection latency (ms)':details.samples.at(-1).details.selected_server?.latency_ms,'Endpoint':details.samples.at(-1).target,'Connected IP':details.samples.at(-1).details.server_ip,'Edge location code':details.samples.at(-1).details.edge_location,'TCP setup latency':details.samples.at(-1).details.tcp_setup_ms?.length?fmt(mean(details.samples.at(-1).details.tcp_setup_ms))+' ms':null}).filter(([,value])=>value!=null).map(([label,value])=><React.Fragment key={label}><dt>{label}</dt><dd>{value}</dd></React.Fragment>)}</dl></section>}{details&&<section><ShareReport report={{results:{[page]:{...details,unit:units[page]}}}}/></section>}{details?.samples.map((r,i)=><details key={i}><summary>Sample {i+1} · {r.status} · {r.message}</summary><p>{r.target}</p><ResultView value={r.details}/></details>)}</>}
 {printing&&<div className="printreport"><h2>Network diagnostic report</h2><p>Live diagnostics · The user is responsible for obtaining explicit owner authorization.</p>{Object.entries(results).map(([n,r])=><article key={n}><h3>{n} · {r.status}</h3><p>{fmt(r.avg)} {units[n]} average · {r.time}</p>{!display.prefs.redact&&r.samples.map((s,i)=><p key={i}>{s.target} · {s.message}</p>)}</article>)}{display.prefs.redact&&<><p>Health score · {health.score??'—'} / 100</p>{stability.rows.length>0&&<p>Stability · {fmt(summary(stability.rows).Median)} ms median · {fmt(summary(stability.rows).Loss)}% loss</p>}{evidence.Bufferbloat&&<p>Load grade · {evidence.Bufferbloat.data.details.load?.grade||'Unclear'}</p>}{survey.rows.map(r=><p key={r.city}>{r.city} · {fmt(r.median)} ms {r.protocol}</p>)}</>}{!display.prefs.redact&&Object.entries(evidence).map(([name,item])=><article key={name}><h3>{name}</h3><ResultView value={item}/></article>)}<p>{footer}</p></div>}{page!=='About'&&<footer>{page==='Overview'&&dashboardReport&&<button onClick={()=>reportDialog.current.showModal()}>Report preview</button>}<button disabled={!entries.length&&!Object.keys(evidence).length} onClick={printReport}>Print / save PDF</button><span title="Measured transfer payload only">{(bytes/1048576).toFixed(1)} MiB · {display.prefs.redact?'Private export · ':''}{active?active+' checks active':loading?'Detecting network…':'Local session'}</span><div>{['txt','json'].map(t=><button key={t} disabled={!entries.length&&!Object.keys(evidence).length} onClick={()=>save(t)}>Export {t.toUpperCase()}</button>)}</div></footer>}</main></div>
}
createRoot(document.getElementById('root')).render(<App/>);

