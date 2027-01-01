import React,{useState} from 'react';
import {Graph} from './workbench.jsx';

/** Render traceroute RTT measurements using selectable chart types and hop indexes for the x-axis. */
export function HopChart({hops}){
 const [type,T]=useState('Line');
 return <><select aria-label="Hop chart type" value={type} onChange={e=>T(e.target.value)}>{['Line','Area','Bars'].map(k=><option key={k}>{k}</option>)}</select><Graph type={type} series={[{name:'Hop latency',unit:'ms',points:hops.filter(h=>h.mean_ms!=null).map(h=>({at:h.hop,value:h.mean_ms,target:'Hop '+h.hop+' · '+h.address,status:h.unanswered+'/3 unanswered',label:'Hop '+h.hop}))}]}/></>
}
