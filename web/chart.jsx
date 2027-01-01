import React, {memo, useEffect, useId, useMemo, useRef, useState} from 'react';

const COLORS = ['#a1dbc8','#d1b5fe','#91ccfa','#f3c597','#f5a9bb','#c8df88'];
const WIDTH = 600;
const HEIGHT = 145;
const LIVE_WINDOW = 30000;
const axisNumber = new Intl.NumberFormat(undefined, {maximumFractionDigits: 2});
const clock = new Intl.DateTimeFormat(undefined, {hour:'numeric',minute:'2-digit',second:'2-digit'});

// Keep short spikes and real endpoint measurements when drawing a long series.
/** Limit SVG samples in a long series by retaining real extrema and the first and last measurements. */
function reduced(points, limit) {
 if (points.length <= limit) return points;
 const result = [points[0]];
 const size = Math.ceil((points.length - 2) / (limit / 2 - 1));
 for (let i = 1; i < points.length - 1; i += size) {
  let low = i, high = i;
  for (let j = i + 1; j < Math.min(i + size, points.length - 1); j++) {
   if (points[j].value < points[low].value) low = j;
   if (points[j].value > points[high].value) high = j;
  }
  result.push(points[Math.min(low, high)]);
  if (low !== high) result.push(points[Math.max(low, high)]);
 }
 return [...result, points.at(-1)];
}

/** Return a readable positive axis ceiling for the largest actual value. */
function roundedCeiling(value) {
 const rawStep = Math.max(value, 0.01) / 3;
 const power = 10 ** Math.floor(Math.log10(rawStep));
 const step = [1, 2, 2.5, 5, 10].find(n => n * power >= rawStep);
 return step * power * 3;
}

/**
 * Convert time-ordered series into visible SVG marks, axes, and inspectable measurements.
 * Viewport width and height are pixels. Bars keep one real peak per time bucket and series.
 * Mixed units use per-series peaks while comparable series share one ceiling.
 */
function makeChart(series, type, zoom, position, rolling, mini, {width,height}) {
 const populated = series.filter(s => s.points.length);
 const start = Math.min(...populated.map(s => s.points[0].at));
 const end = Math.max(...populated.map(s => s.points.at(-1).at));
 const duration = populated.length ? end - start : 0;
 const span = rolling ? LIVE_WINDOW : duration / Math.max(1, zoom);
 const first = rolling ? end - span : start + (duration - span) * position / 100;
 const last = rolling ? end : first + span;
 const bounds = mini ? {left:3,right:width-3,top:3,bottom:height-3} : {left:62,right:width-15,top:12,bottom:height-29};
 const {left, right, top, bottom} = bounds;
 const bars = type === 'Bars';
 const mixed = new Set(populated.map(s => s.unit)).size > 1;
 const laneCount = Math.max(1, populated.length);
 const bucketCount = Math.max(5, Math.min(32, Math.floor((right-left) / (10+laneCount*5))));
 // Reserve half a bucket at the edges so the first and last columns stay whole.
 const binSize = span ? (last - first) / (bucketCount - 1) : 0;
 const barSlot = Math.min(56, (right-left) / (span ? bucketCount : 5));
 const column = barSlot * .78 / laneCount;
 /** Map a measurement timestamp to a nearby bar bucket relative to the left edge of the window. */
 const bucket = at => Math.round((at - first) / binSize);
 /** Convert a measurement timestamp to a horizontal plot position. */
 const x = at => span ? left + (at-first)/span*(right-left) : (left+right)/2;
 const chartSeries = populated.map(s => {
  const index = s.points.findIndex(p => p.at >= first);
  const visible = index < 0 ? [] : s.points.slice(index).filter(p => p.at <= last);
  return {...s, visible, before: rolling && index>0 ? s.points[index-1] : null};
 });
 const ceiling = roundedCeiling(chartSeries.reduce((max, s) =>
  s.visible.reduce((peak, p) => Math.max(peak, p.value), max), 0));
 const marks = [];
 const plots = chartSeries.map((s, i) => {
  const color = s.color || COLORS[i % COLORS.length];
  const peak = mixed ? Math.max(.001, ...s.visible.map(p => p.value)) : ceiling;
  /** Convert a series value to a vertical plot position using the active ceiling. */
  const y = value => bottom - (bottom-top) * Math.max(0,value) / peak;
  let points = [];
  if (bars) {
   const peaks = new Map();
   for (const sample of s.visible) {
    const bin = span ? bucket(sample.at) : 0;
    if (!peaks.has(bin) || peaks.get(bin).value < sample.value) peaks.set(bin, sample);
   }
   /** Return the horizontal center of a grouped bar bucket, leaving room at the edges. */
   const groupX = bin => span ? left + barSlot/2 + bin*(right-left-barSlot)/(bucketCount-1) : (left+right)/2;
   points = [...peaks].map(([bin, sample]) => ({
    ...sample, x:groupX(bin) + (i-(laneCount-1)/2)*column, y:y(sample.value)
   }));
  } else {
   const samples = reduced(s.visible, mini ? 54 : 164);
   points = samples.map(sample => ({...sample, x:x(sample.at), y:y(sample.value)}));
  }
  marks.push(...points.map(p => ({...p, name:s.name, unit:s.unit, color})));
  const linePoints = !bars && s.before ? [{x:x(s.before.at),y:y(s.before.value)},...points] : points;
  const line = linePoints.map((p,i) => (i?'L':'M')+p.x+' '+p.y).join(' ');
  const area = linePoints.length>1 ? line+' L'+linePoints.at(-1).x+' '+bottom+' H'+linePoints[0].x+' Z' : '';
  return {name:s.name, color, line, area, points};
 });
 marks.sort((a,b) => a.x-b.x);
 const labelled = chartSeries[0]?.visible[0]?.label;
 return {bounds, first, last, span, duration, end, mixed, ceiling, plots, marks, column,
  unit:populated[0]?.unit, labelled, populated:populated.length>0};
}

/** Draw stable chart marks in a clipped SVG layer that can translate during live scrolling. */
const Plot = memo(function Plot({chart, type, clipId, track, mini}) {
 const {bottom} = chart.bounds;
 return <g clipPath={`url(#${clipId})`}><g ref={track}>
  {chart.plots.map((plot,i) => <g key={plot.name} style={{color:plot.color}}>
   {type==='Bars' ? plot.points.map(point => <rect key={point.at} className="chart-bar" x={point.x-chart.column*.44}
    y={Math.min(point.y,bottom-1)} width={chart.column*.88} height={Math.max(1,bottom-point.y)} rx={Math.min(2.6,chart.column*.22)}/>) : <>
    {type==='Area'&&plot.area&&<path d={plot.area} fill={`url(#${clipId}-${i})`}/>}
    <path className="chart-line" d={plot.line} vectorEffect="non-scaling-stroke"/>
    {plot.points.length===1&&<circle cx={plot.points[0].x} cy={plot.points[0].y} r={mini?2:3} fill="currentColor"/>}
   </>}
  </g>)}
 </g></g>;
});

/**
 * Render a responsive static or live chart with line, area, or grouped bar presentation.
 * Uses one pointer target to inspect real measurements and keyboard controls for accessible selection.
 */
export function Graph({series, type='Line', mini=false, live=false}) {
 const [range,setRange] = useState(null);
 const [position,setPosition] = useState(100);
 const [selection,select] = useState(null);
 const zoom = range ?? (live ? 0 : 1);
 const rolling = live && zoom === 0;
 const svg = useRef(null);
 const track = useRef(null);
 const previous = useRef(null);
 const [size,setSize] = useState({width:WIDTH,height:HEIGHT});
 useEffect(() => {
  if (!window.ResizeObserver) return;
  const observer = new ResizeObserver(([entry]) => {
   const width = Math.round(entry.contentRect.width);
   const height = Math.round(entry.contentRect.height);
   if (width < 90 || height < 10) return;
   setSize(old => old.width===width && old.height===height ? old : {width,height});
  });
  observer.observe(svg.current);
  return () => observer.disconnect();
 }, []);
 const clipId = 'chart-'+useId().replace(/[^a-z0-9-]/gi,'');
 const chart = useMemo(() => makeChart(series,type,zoom,position,rolling,mini,size), [series,type,zoom,position,rolling,mini,size]);
 const {left,right,top,bottom} = chart.bounds;
 const {marks} = chart;
 const selectedIndex = selection ? marks.findIndex(p => p.at===selection.at && p.name===selection.name) : -1;
 const selected = marks[selectedIndex];

 useEffect(() => {
  const old = previous.current;
  previous.current = rolling && chart.populated ? {end:chart.end,type} : null;
  if (!old || old.type!==type || type==='Bars' || mini || !rolling || window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) return;
  const shift = (chart.end-old.end)/LIVE_WINDOW*(right-left);
  if (shift<=0 || shift>70) return;
  const percent = shift/size.width*100;
  const animation = track.current?.animate?.([{transform:`translateX(${percent}%)`},{transform:'none'}],
   {duration:160,easing:'ease-out'});
  return () => animation?.cancel();
 }, [chart.end,chart.populated,rolling,right,left,type,mini,size.width]);

 /** Select the closest plotted sample to a pointer location in SVG coordinates. */
 function inspect(event) {
  const rect = svg.current.getBoundingClientRect();
  if (!rect.width || !rect.height) return;
  const x = (event.clientX-rect.left)/rect.width*size.width;
  const y = (event.clientY-rect.top)/rect.height*size.height;
  let best, score = Infinity;
  for (const point of marks) {
   const distance = Math.abs(point.x-x) + Math.abs(point.y-y)*.22;
   if (distance<score) { score=distance; best=point; }
  }
  if (!best) return;
  select(old => old?.at===best.at && old.name===best.name ? old : {at:best.at,name:best.name});
 }

 /** Move through plotted samples with the arrow keys or jump to an endpoint with Home or End. */
 function navigate(event) {
  if (event.key==='Escape') { select(null); return; }
  if (!marks.length || !['ArrowLeft','ArrowRight','Home','End'].includes(event.key)) return;
  event.preventDefault();
  const index = event.key==='Home' ? 0 : event.key==='End' ? marks.length-1 :
   Math.max(0, Math.min(marks.length-1,selectedIndex+(event.key==='ArrowLeft'?-1:1)));
  select({at:marks[index].at,name:marks[index].name});
 }

 const ticks = mini ? [0,.5,1] : [0,1/3,2/3,1];
 const detail = selected && [selected.name,axisNumber.format(selected.value)+' '+selected.unit,
  selected.label || clock.format(selected.at),selected.target,selected.status].filter(Boolean).join(' · ');
 return <div className={mini?'mini':'historyPlot'}>
  {!mini&&<button className="expand-chart" title="Fullscreen graph" onClick={e=>document.fullscreenElement?document.exitFullscreen():e.currentTarget.parentElement.requestFullscreen?.()}>⛶</button>}
  <svg className="measurement-chart" ref={svg} viewBox={`0 0 ${size.width} ${size.height}`} preserveAspectRatio="none"
   role="img" aria-label={mini?'Measurement trend':'Measurement history. Use arrow keys to inspect samples.'}
   tabIndex={mini?undefined:0} onKeyDown={mini?undefined:navigate} onPointerLeave={()=>select(null)}>
   <defs>
    <clipPath id={clipId}><rect x={left-1} y={top-1} width={right-left+2} height={bottom-top+2}/></clipPath>
    {type==='Area'&&chart.plots.map((p,i)=><linearGradient key={p.name} id={`${clipId}-${i}`} x1="0" x2="0" y1="0" y2="1">
     <stop offset="0" stopColor={p.color} stopOpacity=".32"/><stop offset="1" stopColor={p.color} stopOpacity=".025"/>
    </linearGradient>)}
   </defs>
   {ticks.map(t => {
    const y = bottom-(bottom-top)*t;
    const label = chart.mixed ? Math.round(t*100)+'%' : axisNumber.format(chart.ceiling*t);
    return <g key={t}><line className={t?'chart-grid':'chart-baseline'} x1={left} x2={right} y1={y} y2={y} vectorEffect="non-scaling-stroke"/>
     {!mini&&chart.populated&&<text className="chart-axis" x={left-9} y={y+3} textAnchor="end">{label}</text>}
    </g>;
   })}
   {!mini&&chart.populated&&chart.span>0&&[0,.5,1].map(t=>{
    const at=chart.first+chart.span*t;
    if(size.width<340 && t===.5)return null;
    const label=rolling ? ['−30 s','−15 s','Latest'][t*2] : chart.labelled ? (chart.labelled.startsWith('Hop ') ? 'Hop '+Math.round(at) : clock.format(at)) : clock.format(at);
    return <text className="chart-axis" key={t} x={left+(right-left)*t} y={size.height-8} textAnchor={t===0?'start':t===1?'end':'middle'}>{label}</text>;
   })}
   <Plot chart={chart} type={type} clipId={clipId} track={track} mini={mini}/>
   {!mini&&selected&&<g pointerEvents="none">
    <line className="chart-cursor" x1={selected.x} x2={selected.x} y1={top} y2={bottom} vectorEffect="non-scaling-stroke"/>
    {type!=='Bars'&&<circle cx={selected.x} cy={selected.y} r="4" fill={selected.color} stroke="var(--panel)" strokeWidth="1.6" vectorEffect="non-scaling-stroke"/>}
   </g>}
   {!mini&&<rect className="chart-hit" x={left} y={top} width={right-left} height={bottom-top} fill="transparent"
    onPointerMove={inspect} onPointerDown={inspect}/>}
  </svg>
  {!mini&&chart.populated&&(chart.duration>0||live)&&<div className="chart-window"><label>Time range
   <select value={rolling?0:zoom||1} onChange={e=>{setRange(Number(e.target.value));setPosition(100);select(null)}}>
    {live&&<option value={0}>Live · last 30 seconds</option>}<option value={1}>Full run</option><option value={2}>Half run</option><option value={4}>Quarter run</option>
   </select></label>
   {zoom>1&&<label>Position <input type="range" min="0" max="100" value={position} onChange={e=>{setPosition(Number(e.target.value));select(null)}}/></label>}
  </div>}
  {!mini&&<small className="chart-detail">{detail||(!chart.populated?'Awaiting measurements':[
   chart.mixed?'Percent of each series peak':chart.unit+' scale',type==='Bars'?'Peak sample per time bucket':'Select a sample to inspect it'
  ].join(' · '))}</small>}
 </div>;
}
