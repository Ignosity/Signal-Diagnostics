import {request} from './session.js';
import React,{useEffect,useRef,useState} from 'react';

import catalog from './https-regions.json';
import epicCities from './icmp-regions.json';
const profiles={
 "Counter-Strike 2": [
  "Frankfurt",
  "Virginia",
  "São Paulo",
  "Tokyo",
  "Mumbai",
  "Dubai",
  "Sydney",
  "Cape Town",
  "Taipei"
 ],
 "Dota 2": [
  "Frankfurt",
  "Vienna",
  "Stockholm",
  "Virginia",
  "California",
  "Singapore",
  "Sydney",
  "Tokyo",
  "Mumbai",
  "Dubai",
  "Cape Town",
  "São Paulo",
  "Santiago (GCP)",
  "Taipei"
 ],
 "Deadlock": [
  "Frankfurt",
  "Vienna",
  "Virginia",
  "California",
  "Singapore",
  "Tokyo",
  "Sydney",
  "São Paulo",
  "Mumbai",
  "Dubai",
  "Cape Town"
 ],
 "League of Legends": [
  "Amsterdam",
  "Frankfurt",
  "Sofia",
  "Stockholm",
  "Ohio",
  "São Paulo",
  "Miami",
  "Santiago (GCP)",
  "Seoul",
  "Tokyo",
  "Sydney",
  "Singapore",
  "Taipei",
  "Bangkok"
 ],
 "Valorant": [
  "Paris",
  "Virginia",
  "São Paulo",
  "Miami",
  "Seoul",
  "Tokyo",
  "Singapore",
  "Mumbai",
  "Sydney",
  "Hong Kong"
 ],
 "Mobile Legends: Bang Bang": [
  "Singapore",
  "Jakarta",
  "Manila",
  "Malaysia",
  "Bangkok",
  "Virginia",
  "São Paulo",
  "Frankfurt",
  "Dubai",
  "Mumbai"
 ],
 "PUBG: Battlegrounds": [
  "Seoul",
  "Singapore",
  "Virginia",
  "São Paulo",
  "Frankfurt",
  "Stockholm"
 ],
 "PUBG Mobile": [
  "Virginia",
  "São Paulo",
  "Frankfurt",
  "Hong Kong",
  "Tokyo",
  "Dubai"
 ],
 "Rocket League": [
  "Ohio",
  "Dallas (GCP)",
  "California",
  "Frankfurt",
  "São Paulo",
  "Dubai",
  "Mumbai",
  "Hong Kong",
  "Singapore",
  "Tokyo",
  "Sydney",
  "Cape Town"
 ],
 "Heroes of Newerth": [
  "Falkenstein",
  "Virginia",
  "California",
  "São Paulo",
  "Bangkok",
  "Singapore",
  "Dubai",
  "Sydney"
 ],
 "Discord voice": [
  "Virginia",
  "Ohio",
  "Dallas (GCP)",
  "California",
  "São Paulo",
  "Amsterdam",
  "Johannesburg (GCP)",
  "Mumbai (GCP)",
  "Singapore",
  "Hong Kong",
  "Tokyo (GCP)",
  "Seoul (GCP)",
  "Sydney"
 ],
 "Fortnite": [
  "Oregon",
  "California",
  "Ohio",
  "Virginia",
  "London",
  "Paris",
  "Frankfurt",
  "São Paulo",
  "Tokyo",
  "Sydney",
  "Bahrain",
  "Mumbai",
  "Tel Aviv",
  "Querétaro"
 ]
};

import {geoEquirectangular,geoPath} from 'd3-geo';
import {feature} from 'topojson-client';
import atlas from 'world-atlas/countries-110m.json';
import {MapPin,Play,Square} from 'lucide-react';


import {geoDistance} from 'd3-geo';
import beacons from './beacons.json';
const all='All networks';
/** Normalize a provider-specific city label to its combined map name. */
const cityName=name=>name.replace(/ \(GCP\)$/,'');
for(const name of Object.keys(profiles))profiles[name]=[...new Set(profiles[name].map(cityName))];
profiles.Fortnite=Object.keys(epicCities);
profiles[all]=[...new Set([...Object.keys(beacons),...Object.keys(catalog).map(cityName),...profiles.Fortnite])];
const coordinates=Object.fromEntries(Object.entries({...beacons,...catalog}).map(([city,[code,x,y]])=>[cityName(city),[x,y]]));
Object.assign(coordinates,{'Northern California':coordinates.California,Iowa:[-93.6,41.6],Texas:coordinates.Dallas,
 Mexico:coordinates.Querétaro,'United Kingdom':coordinates.London,France:coordinates.Paris,Germany:coordinates.Frankfurt,Israel:coordinates['Tel Aviv']});
/** Order catalog items by geographic distance from the detected origin when one exists. */
export function nearest(items,origin){
 if(!origin)return items;
 /** Compute spherical distance for one catalog item or return Infinity for an unknown place. */
 function distance(item){
  const city=Array.isArray(item)?item[0]:item;
  const point=coordinates[city]||(/^Singapore /.test(city)?coordinates.Singapore:null);
  return point?geoDistance(origin,point):Infinity;
 }
 return [...items].sort((a,b)=>distance(a)-distance(b));
}

/** Coordinate a cancellable regional survey shared between the dashboard and Game Ping pages. */
export function useSurvey(accepted,record){
 const [origin,setOrigin]=useState(null),[rows,setRows]=useState([]),[active,setActive]=useState('');
 const job=useRef(null);
 /** Request allowed regional measurements one city at a time, publishing results while the survey runs. */
 async function run(targets=profiles[all],fresh=false){
  if(!accepted||job.current)return;
  const controller=new AbortController(), {signal}=controller;
  job.current=controller;
  let point=origin, results=fresh?[]:rows.filter(row=>!targets.includes(row.city));
  setRows(results);
  try{
   if(!point){
    setActive('Locating…');
    try{point=await request('/origin',{},signal);if(!signal.aborted)setOrigin(point)}
    catch{point=null}
   }
   for(const city of nearest(targets,point)){
    if(signal.aborted)break;
    setActive(city);
    const start=performance.now();
    let row;
    try{row=await request('/beacon',{city},signal)}
    catch(e){row={count:0,error:e.message}}
    if(signal.aborted)break;
    results=[...results,{city,...row}].sort((a,b)=>(a.median??Infinity)-(b.median??Infinity));
    setRows(results);
    record(all,{rows:results});
    if(results.length<profiles[all].length&&targets.length>1)await new Promise(resolve=>setTimeout(resolve,850-(performance.now()-start)));
   }
  }finally{if(job.current===controller){job.current=null;setActive('')}}
 }
 /** Abort browser requests for the current survey. */
 const stop=()=>job.current?.abort();
 useEffect(()=>stop,[accepted]);
 /** Abort the survey and remove all transient region results and active labels. */
 function clear(){stop();job.current=null;setActive('');setRows([])}
 return {clear,origin,rows,active,cities:nearest(profiles[all],origin),run,stop};
}
const projection=geoEquirectangular().scale(900/(2*Math.PI)).translate([450,210]);
const land=geoPath(projection)(feature(atlas,atlas.objects.countries));
/** Format a regional latency in milliseconds or indicate that it is missing. */
const rate=value=>value==null?'—':value.toFixed(1)+' ms';
/** Choose a marker color from regional latency thresholds, with a neutral color for missing results. */
const color=value=>value==null?'#92a8c3':value<60?'#56ebbc':value<120?'#f4c56b':'#ff8396';

/** Estimate region suitability using median latency, jitter, reply loss, and a protocol allowance. */
function ranking(row){
 const primary=row.checks?.find(c=>c.protocol===row.protocol&&c.median===row.median);
 if(!primary||!Number.isFinite(row.median))return Infinity;
 const missed=['UDP','ICMP'].includes(row.protocol)?(3-primary.count)*35:0;
 return row.median+2*(primary.jitter_ms||0)+missed+({UDP:0,ICMP:5,TCP:25,HTTPS:35}[row.protocol]||0);
}
/** Group nearby map markers according to their screen distance and current zoom. */
function cluster(cities,scale,width){
 const groups=[];
 for(const city of cities){
  const [x,y]=projection(coordinates[city]);
  const group=scale<5&&groups.find(g=>Math.hypot(g.x-x,g.y-y)*scale*width/900<15);
  if(group)group.members.push(city);
  else groups.push({city,x,y,members:[city]});
 }
 return groups;
}

/** Render the proportional interactive map with ranked markers, optional heat overlay and selection. */
export function ProbeMap({cities=profiles[all],rows=[],select,active,compact=false,stop,origin}){
 const [focus,setFocus]=useState(null);
 const selected=rows.find(r=>r.city===focus);
 const [view,V]=useState({z:1,x:0,y:0}),[heat,H]=useState(false),[width,W]=useState(700);
 const plane=useRef(null),drag=useRef(null),container=useRef(null);
 useEffect(()=>{
  if(!window.ResizeObserver)return;
  const observer=new ResizeObserver(([entry])=>W(entry.contentRect.width||700));
  observer.observe(plane.current);return ()=>observer.disconnect();
 },[]);
 /** Set zoom and clamp pan offsets so the map stays within its viewport. */
 function change(z,x=0,y=0){
  const limit=Math.max(0,(z-1)*50);
  /** Clamp one translation component to the amount permitted by the current zoom. */
  const cap=v=>Math.max(-limit,Math.min(limit,v));
  V({z:Math.max(1,Math.min(8,z)),x:cap(x),y:cap(y)});
 }
 /** Scale the map and pan offsets around the existing view. */
 function zoom(z){change(z,view.x*z/view.z,view.y*z/view.z)}
 const from=origin&&projection(origin),target=focus||active;
 const to=coordinates[target]&&projection(coordinates[target]);
 const groups=cluster(cities,view.z,width);
 useEffect(()=>{
  const element=plane.current;
  /** Use wheel events to zoom the map without scrolling the surrounding page. */
  function wheel(e){e.preventDefault();zoom(e.deltaY<0?Math.min(8,view.z*2):Math.max(1,view.z/2))}
  element.addEventListener('wheel',wheel,{passive:false});
  return ()=>element.removeEventListener('wheel',wheel);
 },[view]);

 return <div ref={container} className={'atlas '+(compact?'compact':'')}>
  <div className={cities.length>10?"geography dense":"geography"} onMouseLeave={()=>setFocus(null)}>
   <div className="map-buttons">
    <button title="Zoom in" disabled={view.z>=8} onClick={()=>zoom(view.z*2)}>+</button>
    <button title="Zoom out" disabled={view.z<=1} onClick={()=>zoom(view.z/2)}>−</button>
    <button title="Reset view" onClick={()=>change(1)}>⌂</button>
    <button aria-pressed={heat} onClick={()=>H(!heat)}>Heat</button>
    <button title="Fullscreen map" onClick={()=>document.fullscreenElement?document.exitFullscreen():container.current.requestFullscreen?.()}>⛶</button>
   </div>
   <div className="map-plane" ref={plane} style={{transform:'translate('+view.x+'%,'+view.y+'%) scale('+view.z+')','--inverse':1/view.z}}

    onPointerDown={e=>{if(e.target.closest('button'))return;drag.current=[e.clientX,e.clientY,view.x,view.y];plane.current.setPointerCapture(e.pointerId)}}
    onPointerMove={e=>{if(!drag.current)return;const [x,y,dx,dy]=drag.current;change(view.z,dx+(e.clientX-x)*100/width,dy+(e.clientY-y)*250/width)}}
    onLostPointerCapture={()=>drag.current=null}>
   <svg preserveAspectRatio="xMidYMid meet" viewBox="0 0 900 360" aria-hidden="true"><path d={land} fill="#233c50" stroke="#435c70" strokeWidth=".7"/>
    {heat&&rows.filter(r=>r.median!=null).map(r=>{const [x,y]=projection(coordinates[r.city]);return <circle key={r.city} cx={x} cy={y} r="32" fill={color(r.median)} opacity=".4" style={{filter:'blur(10px)'}}/>})}
    {from&&to&&<path className="arc" d={`M${from} Q${(from[0]+to[0])/2} ${Math.max(4,Math.min(from[1],to[1])-50)} ${to}`} stroke="#abedff" strokeWidth={1.5/view.z} fill="none"/>}
    {from&&<circle cx={from[0]} cy={from[1]} r={6/view.z} fill="white" stroke="#068aab" strokeWidth={3/view.z}/>}</svg>
   {groups.map(({city,x,y,members})=>{
    if(members.length>1){
     const best=rows.find(r=>members.includes(r.city)&&r.median!=null);
     return <button key={city} title={members.join(', ')} className={'beacon cluster '+(members.includes(active)?'testing':'')} aria-label={'Zoom into '+members.join(', ')} style={{left:x/9+'%',top:y/3.6+'%','--tone':color(best?.median)}} onClick={()=>{const z=Math.min(8,view.z*2);change(z,(50-x/9)*z,(50-y/3.6)*z)}}>{members.length}</button>
    }
    const row=rows.find(r=>r.city===city);
    return <button type="button" key={city} className={'beacon '+(active===city?'testing':'')} style={{left:x/9+'%',top:y/3.6+'%','--tone':color(row?.median)}}
     aria-label={city+' '+rate(row?.median)} onMouseEnter={()=>setFocus(city)} onBlur={()=>setFocus(null)} onFocus={()=>setFocus(city)} onClick={()=>{setFocus(city);select?.(city)}}>
     <span style={{left:x>825?"auto":undefined,right:x>825?0:undefined,transform:x>825?"none":undefined}}>{row?.median!=null?Math.round(row.median)+' ms':city}</span></button>
   })}
   </div>
  </div>
  <div className="map-caption"><MapPin size={14}/>{focus?focus+' · '+(selected?selected.count?rate(selected.median)+' · '+selected.protocol:'Unavailable':'Awaiting probe'):active?active+' · '+rows.length+'/'+cities.length:rows[0]?.median!=null?'Fastest · '+rows[0].city+' · '+rate(rows[0].median)+' · '+rows[0].protocol:'Regional latency'+' · '+rows.length+' checked'}
  {cities.length>10&&!origin&&rows.length>0?<small>IP location unavailable · catalog order</small>:null}{compact&&active&&<button onClick={stop}>Stop</button>}{compact&&<button onClick={()=>select()}>Game Ping ↗</button>}</div>
 </div>
}

/** Show game-filtered survey results, method and provider filters, and pinned region comparisons. */
export function RegionPing({policy,initialCity,survey,restart}){
 const [game,setGame]=useState(all);
 const [selected,setSelected]=useState(initialCity);
 const {active,origin,run,stop}=survey;
 const [protocol,filter]=useState('Any'),[provider,network]=useState('Any'),[limit,cap]=useState(0),[picked,pick]=useState([]);
 const scope=nearest(profiles[game],origin);
 const measured=survey.rows.filter(row=>scope.includes(row.city));
 const rows=measured.map(row=>{
  if(protocol==='Any'&&provider==='Any')return row;
  const c=row.checks?.find(c=>(protocol==='Any'||protocol===c.protocol)&&(provider==='Any'||provider===c.provider)&&c.median!=null);
  return c?{...row,...c}:null;
 }).filter(row=>row&&(!limit||(row.median!=null&&row.median<=limit))).sort((a,b)=>(a.median??Infinity)-(b.median??Infinity));
 const cities=protocol==='Any'&&provider==='Any'&&!limit?scope:rows.map(r=>r.city);
 const best=[...rows].filter(r=>Number.isFinite(ranking(r))).sort((a,b)=>ranking(a)-ranking(b))[0];

 /** Start the requested regional scope through the shared confirmation and restart flow. */
 const compare=targets=>restart(fresh=>run(targets,fresh),measured.some(row=>targets.includes(row.city)),'map');
 const choice=rows.find(row=>row.city===selected);
 return <>
  <section className="probe-controls"><label>Region filter<select value={game} onChange={e=>{setGame(e.target.value);pick([]);setSelected('')}}>{Object.keys(profiles).sort().map(name=><option key={name}>{name}</option>)}</select></label>
   <button className="primary" disabled={!policy?.accepted} onClick={()=>active?stop():compare(scope)}>{active?<><Square size={14}/> Stop</>:<><Play size={14}/> Compare {scope.length} regions</>}</button>
   <small role="status">{active?'Testing '+active+' · ':''}{measured.length} of {scope.length} checked</small>
  </section>
  <section className="probe-controls">
  <label>Protocol<select value={protocol} onChange={e=>filter(e.target.value)}>{['Any','UDP','ICMP','TCP','HTTPS'].map(x=><option key={x}>{x}</option>)}</select></label>
  <label>Provider<select value={provider} onChange={e=>network(e.target.value)}>{['Any',...new Set(survey.rows.flatMap(r=>r.checks?.map(c=>c.provider).filter(Boolean)||[]))].map(x=><option key={x}>{x}</option>)}</select></label>
  <label>Latency<select value={limit} onChange={e=>cap(+e.target.value)}>{[0,60,100,150,250].map(x=><option key={x} value={x}>{x?x+' ms or less':'Any'}</option>)}</select></label>
  {best?<strong>Suggested · {best.city} · {rate(best.median)} · {best.protocol}</strong>:<small>No matching measurements</small>}
  </section>
  <div className="probe-grid"><section><div className="panel-heading"><h2>Regional latency</h2><small>UDP · ICMP · TCP · HTTPS</small></div>
   <ProbeMap origin={origin} key={game} cities={cities} rows={rows} active={active} select={setSelected}/>
   <div className="bands">● Under 60 ms　 <span>● 60–119 ms</span>　 <b>● 120+ ms</b></div>
  </section><section><h3>Region ranking</h3>
  {[...rows,...cities.filter(city=>!rows.some(row=>row.city===city)).map(city=>({city}))].map(row=><button key={row.city} className={'rank '+(selected===row.city?'chosen':'')} onClick={()=>setSelected(row.city)}><span>{row.city} <small>{row.protocol}</small></span><span style={{color:color(row.median)}}>{active===row.city?'Testing…':row.error&&!row.count?'Inconclusive':rate(row.median)}</span></button>)}
  </section></div>
  <details><summary>How regions are ranked</summary>Suggested region minimizes median plus twice the jitter, 35 ms per missing UDP or ICMP reply and a protocol allowance of 0 / 5 / 25 / 35 ms for UDP / ICMP / TCP / HTTPS. This is a short-sample heuristic. The map line shows geographic separation, not the network route. Click a numbered cluster to zoom.</details>
  {picked.length>0&&<section><div className="health-grid">{picked.map(city=>{const r=rows.find(row=>row.city===city);return <div key={city}><strong>{city}</strong><h3>{rate(r?.median)} {r?.protocol}</h3><small>Jitter {rate(r?.checks?.find(c=>c.protocol===r.protocol&&c.median===r.median)?.jitter_ms)}</small></div>})}</div><button onClick={()=>pick([])}>Clear comparison</button></section>}
  {selected&&<section><div className="row"><button disabled={!choice} onClick={()=>pick(old=>[...old.filter(x=>x!==selected),selected].slice(-3))}>Pin to compare</button><h3>{selected} · {choice?.protocol?rate(choice.median)+' · '+choice.protocol:choice?'Inconclusive':'Awaiting measurement'}</h3><button disabled={!!active||!policy?.accepted} onClick={()=>compare([selected])}>Test this region</button></div>
   {choice?.checks?.map((c,i)=><div className="protocol-result" key={i}><strong>{c.protocol} · {c.provider}</strong><span>{c.host}</span><span>{c.samples_ms?.map(rate).join(' / ')} {c.error} {c.jitter_ms!=null?' · Jitter '+rate(c.jitter_ms):''}</span></div>)}
   {!choice?.checks&&choice?.error&&<p role="alert">{choice.error}</p>}</section>}
  <p>Each region shows its first successful method in this order — GameLift UDP, Epic ICMP, TCP connect, then HTTPS. Only available targets are checked. TCP uses the web connection’s first handshake. Other methods show median latency. Different hosts and provider edges can follow different routes.</p>
 </>;
}
