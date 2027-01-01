// Verify health diagnostics are opt-in, score available results, and render the grouped throughput chart correctly.
const fs=require('fs'),{JSDOM}=require('../node_modules/.ui-verification/node_modules/jsdom')
const w=new JSDOM('<div id="root"></div><div id="app"></div>',{runScripts:'outside-only',url:'http://localhost/'}).window
let calls=[]
const assert=require('assert'),d=w.document
let skip=false
w.HTMLDialogElement.prototype.showModal=function(){this.open=true}
w.HTMLDialogElement.prototype.close=function(){this.open=false}
w.fetch=async(p,o)=>{calls.push(p);return {ok:true,json:async()=>p==='/profile'?{health:{state:'Not checked',events:[],gateway:'192.0.2.1',peers:{},adapter:'Ethernet',wired:true,rate:10,peak:100},options:{dns_servers:[],ping_mode:'custom',speed_mode:'custom',ping:'example.com',timeout:4},providers:{},resolvers:[]}:p==='/policy'?{accepted:true}:p==='/clear-preference'?{accepted:true,skip_clear:skip=JSON.parse(o.body).enabled}:p==='/origin'?[72.8,19.1]:p==='/beacon'?{count:3,protocol:'UDP',median:25}:p==='/health'?{state:'Reachable',events:[],adapter:'Ethernet',wired:true,rate:10,peak:100,gateway:'192.0.2.1',gateway_ms:null,peers:{a:12,b:13}}:p==='/sample'?{test:JSON.parse(o.body).name,status:'PASS',details:{download_mbps:40,upload_mbps:9,average_ms:48,round_trip_ms:[47,49],packets_sent:4,packets_received:4},target:'example.com'}:[]}}
w.eval(fs.readFileSync('web/app.js','utf8'))
// Allow React to process pending state, locate a labeled button, or inspect the shared confirmation dialog.
const wait=()=>new Promise(r=>setTimeout(r,120)),btn=t=>[...d.querySelectorAll('button')].find(b=>b.textContent.trim()===t),dialog=()=>d.querySelector('.clear-dialog')
;(async()=>{
 for(let i=0;i<30&&!d.querySelector('.health-chip')?.textContent.includes('10 Mbps');i++)await wait()
 assert(!calls.includes('/health'))
 btn('Network health').click();await wait()
 assert(d.body.textContent.includes('Reduced Ethernet speed'))
 btn('Check now').click();await wait()
 assert(d.body.textContent.includes('67/100'))
 assert(d.body.textContent.includes('Gateway did not answer ping'))
 btn('Start monitoring').click();await wait()
 assert(btn('Stop monitoring'))
 btn('Stop monitoring').click();await wait()
 assert(btn('Start monitoring'))
 btn('Dashboard').click();await wait()
 btn('Run diagnostics').click();await wait()
 if(dialog().open){btn('Proceed').click();await wait()}
 for(let i=0;i<30&&calls.filter(path=>path==='/sample').length<6;i++)await wait()
 const chartType=d.querySelector('select[aria-label="Chart type"]')
 chartType.value='Bars'
 chartType.dispatchEvent(new w.Event('change',{bubbles:true}))
 await wait()
 const plot=d.querySelector('.history-panel .measurement-chart')
 const bars=[...plot.querySelectorAll('.chart-bar')]
 assert.equal(bars.length,2)
 assert(bars.every(bar=>+bar.getAttribute('width')>7))
 assert.notEqual(bars[0].getAttribute('x'),bars[1].getAttribute('x'))
 assert.equal(plot.querySelectorAll('circle').length,0)
 plot.dispatchEvent(new w.KeyboardEvent('keydown',{key:'Home',bubbles:true}))
 await wait()
 assert.match(d.querySelector('.history-panel .chart-detail').textContent,/Mbps/)
 assert.equal(plot.querySelectorAll('.chart-hit').length,1)
 btn('Network health').click();await wait()
 for(const title of ['Gaming','Video calls']){
  const card=[...d.querySelectorAll('.health-grid>div')].find(el=>el.querySelector('small')?.textContent===title)
  assert.equal(card.querySelector('h3').textContent,'Good')
 }
 btn('Settings').click();await wait()
 assert(!d.body.textContent.includes('Enterprise Mode'))
 console.log('Passed opt-in, link warning, score and monitor controls')
 w.close()
})().catch(e=>{console.error(e);process.exit(1)})
