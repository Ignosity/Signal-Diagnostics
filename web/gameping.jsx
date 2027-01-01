import {nearest} from './regionping.jsx';
import React,{useEffect,useRef,useState} from 'react';
import {request} from './session.js';

const epic='https://www.epicgames.com/help/c-34254770/c-38015632/a22355516';
const wg='https://wargaming.net/support/en/products/wot/article/10252/';
const fortnite=[
 ['Oregon','or'],['Northern California','ncal'],['Iowa','ia'],['Texas','tx'],['Mexico','mx'],
 ['Ohio','oh'],['Virginia','va'],['United Kingdom','gb'],['France','fr'],['Germany','de'],
 ['São Paulo','sao'],['Tokyo','tok'],['Sydney','syd'],['Bahrain','bah'],['Mumbai','mum'],['Israel','il']
].map(([region,code])=>[region,'ping-'+code+'.ds.on.epicgames.com']);
const catalog={
 Fortnite:{source:epic,kind:'Epic regional test host',endpoints:fortnite},
 'World of Tanks':{source:wg,kind:'Wargaming support target',endpoints:[['Asia 1','wotasia1.login.wargaming.net']]},
 'World of Tanks Blitz':{source:wg,kind:'Wargaming support target',endpoints:[['Singapore 0','login0.wotblitz.asia'],['Singapore 1','login1.wotblitz.asia'],['Singapore 2','login2.wotblitz.asia']]},
 'World of Warplanes':{source:wg,kind:'Wargaming support target',endpoints:[['Singapore','login-sg.worldofwarplanes.com']]},
 'World of Warships':{source:wg,kind:'Wargaming support target',endpoints:[['Asia 1','login1.worldofwarships.jp'],['Asia 2','login2.worldofwarships.jp']]},
};
const games=Object.keys(catalog).sort((a,b)=>a.localeCompare(b));
/** Format a finite game latency in milliseconds or show an unavailable marker. */
const ms=value=>Number.isFinite(value)?value.toFixed(1)+' ms':'—';

/** Wait between direct ICMP samples or resolve early when the run is aborted. */
function pause(signal){
 return new Promise(resolve=>{
  /** Clear the pacing timer and remove its abort listener before resolving the wait. */
  function done(){clearTimeout(timer);signal.removeEventListener('abort',done);resolve()}
  const timer=setTimeout(done,850);
  signal.addEventListener('abort',done,{once:true});
 });
}

/** Render the direct ICMP workflow using game presets or a user-supplied host. */
export function GamePing({policy,record,origin,locating,restart}){
 const [game,G]=useState('Fortnite'),[host,H]=useState(''),[rows,R]=useState([]),[progress,P]=useState(''),[error,E]=useState('');
 const [sorted,S]=useState(false);
 const job=useRef(null), entry=catalog[game], endpoints=nearest(entry.endpoints,origin);
 useEffect(()=>()=>job.current?.abort(),[]);
 /** Change the selected game and reset direct probe input, results and sort state. */
 function select(name){G(name);H('');R([]);E('');S(false)}
 /** Measure direct ICMP latency for the specified targets and record the completed rows. */
 async function run(targets,kind){
  if(job.current||!targets.length)return;
  const controller=new AbortController(), {signal}=controller;job.current=controller;
  E('');R([]);S(false);
  const measured=[];
  try{
   for(const [region,address] of targets){
    if(signal.aborted)break;
    P('Testing '+region+' ('+(measured.length+1)+' / '+targets.length+')');
    try{
     const result=await request('/sample',{name:'Ping',options:{ping:address,timeout:7}},signal);
     measured.push({region,address,kind,status:result.status,message:result.message,
      average_ms:result.details?.average_ms,jitter_ms:result.details?.jitter_ms,
      replies:result.details?.packets_received, sent:result.details?.packets_sent});
    }catch(e){if(signal.aborted)break;measured.push({region,address,kind,status:'INCONCLUSIVE',message:e.message})}
    R([...measured]);
    if(measured.length<targets.length)await pause(signal);
   }
   if(!signal.aborted&&measured.length)record('Game Ping',{game,mode:'ICMP echo',complete:measured.length===targets.length,regions:measured});
   if(signal.aborted)E('Stopped. Completed measurements are retained.');
  }finally{job.current=null;P('')}
 }
 const results=new Map(rows.map(row=>[row.address,row]));
 const shown=rows.length&&rows[0].kind==='User-supplied host'?[[rows[0].region,rows[0].address]]:endpoints;
 const ordered=sorted?[...shown].sort((a,b)=>(results.get(a[1])?.average_ms??Infinity)-(results.get(b[1])?.average_ms??Infinity)):shown;
 return <><section><div className="tool-run"><label>Game<select disabled={!!progress} value={game} onChange={e=>select(e.target.value)}>{games.map(name=><option key={name}>{name}</option>)}</select></label>
 <button className="primary" disabled={locating||!!progress||!policy?.accepted} onClick={()=>restart(()=>run(endpoints,entry.kind),!!rows.length)}>Test {endpoints.length} {endpoints.length===1?'host':'hosts'}</button>
 {progress&&<button onClick={()=>job.current?.abort()}>Stop</button>}</div>
 <p>ICMP round-trip times to {entry.kind.toLowerCase()}s. Match routing and in-game latency can differ. <a href={entry.source} target="_blank" rel="noreferrer">Publisher support</a></p>
 {progress&&<p role="status">{progress}</p>}{error&&<p role="status">{error}</p>}</section>
 {shown.length>0&&<section><div className="row"><h3>Server latency</h3><label className="choice"><input type="checkbox" checked={sorted} onChange={e=>S(e.target.checked)}/> Fastest replies first</label></div>
 <table><thead><tr>{['Region','Host','Average','Jitter','Echo replies','Status'].map(c=><th key={c}>{c}</th>)}</tr></thead><tbody>
 {ordered.map(([region,address])=>{const r=results.get(address);return <tr key={address}><td>{region}</td><td>{address}</td><td>{ms(r?.average_ms)}</td><td>{ms(r?.jitter_ms)}</td><td>{r?.sent>0?(r.replies??0)+' / '+r.sent:'—'}</td><td>{r?.message||'Ready'}</td></tr>})}
 </tbody></table></section>}
 <section><h3>Server address</h3><div className="tool-run"><label>Hostname or IP<input disabled={!!progress} value={host} onChange={e=>H(e.target.value)} placeholder="Enter a host you have permission to test"/></label>
 <button disabled={!!progress||!policy?.accepted||!host.trim()} onClick={()=>restart(()=>run([['Custom',host.trim()]],'User-supplied host'),!!rows.length)}>Test address</button></div></section></>;
}
