// Verify map interactions, stability controls, themes, local trends and redacted JSON exports using mocked API responses.
const fs=require('fs'),{JSDOM}=require('../node_modules/.ui-verification/node_modules/jsdom')
const w=new JSDOM('<div id="root"></div><div id="app"></div>',{runScripts:'outside-only',url:'http://localhost/'}).window
let calls=[]
const assert=require('assert'),d=w.document
let skip=false
w.HTMLDialogElement.prototype.showModal=function(){this.open=true}
w.HTMLDialogElement.prototype.close=function(){this.open=false}
w.fetch=async(p,o)=>{calls.push(p);return {ok:true,json:async()=>p==='/profile'?{gateway:'192.0.2.1',options:{speed_url:'https://private.example',upload_url:'https://private.example/post',dns_servers:[],ping_mode:'custom',speed_mode:'custom'},providers:{},resolvers:[]}:p==='/policy'?{accepted:true}:p==='/clear-preference'?{accepted:true,skip_clear:skip=JSON.parse(o.body).enabled}:p==='/origin'?[72.8,19.1]:p==='/beacon'?{count:3,protocol:'UDP',median:25,checks:[{protocol:'UDP',provider:'GameLift',count:3,median:25,jitter_ms:1}]}:p==='/sample'?{test:'Ping',status:'PASS',details:{average_ms:30,packets_sent:1},target:'private.example'}:[]}}
w.eval(fs.readFileSync('web/app.js','utf8'))
// Allow React to process pending state, locate a labeled button, or inspect the shared confirmation dialog.
const wait=()=>new Promise(r=>setTimeout(r,120)),btn=t=>[...d.querySelectorAll('button:not(.palette button)')].find(b=>b.textContent.trim()===t),dialog=()=>d.querySelector('.clear-dialog')

;(async()=>{
 await wait();await wait()
 assert(d.querySelector('.cluster'))
 d.querySelector('[title="Zoom in"]').click();await wait()
 assert(d.querySelector('.map-plane').style.transform.includes('scale(2)'))
 btn('Game Ping').click();await wait()
 assert(!calls.includes('/origin')&&!calls.includes('/beacon'))
 ;[...d.querySelectorAll('.probe-controls button')].find(b=>b.textContent.includes('Compare')).click();await wait()
 assert(d.body.textContent.includes('Suggested'))
 d.querySelector('.rank').click();await wait();btn('Pin to compare').click();await wait()
 assert(btn('Clear comparison'))
 btn('Stability').click();await wait()
 btn('Start stability test').click();await wait();btn('Pause').click();await wait()
 assert(btn('Resume'));btn('Stop').click();await wait()
 assert(d.body.textContent.includes('30 ms'))
 btn('Bufferbloat').click();await wait();btn('Review endpoints').click();await wait()
 assert(btn('Authorize & run load test'));btn('Cancel') // dialog also has Cancel
 btn('Settings').click();await wait()
 const theme=[...d.querySelectorAll('select')].find(x=>x.value==='Dark')
 theme.value='OLED';theme.dispatchEvent(new w.Event('change',{bubbles:true}));await wait()
 assert.equal(d.documentElement.dataset.theme,'OLED')
 w.dispatchEvent(new w.KeyboardEvent('keydown',{key:'k',ctrlKey:true}));await wait()
 assert(d.querySelector('dialog.palette').open)
 const item=[...d.querySelectorAll('dialog.palette button')].find(b=>b.textContent==='Trends')
 item.click();await wait();assert(d.body.textContent.includes('Hourly averages'))
 let exported
 w.URL.createObjectURL=b=>{exported=b;return 'blob:local'}
 w.HTMLAnchorElement.prototype.click=()=>{}
 w.URL.revokeObjectURL=()=>{}
 btn('Export JSON').click();await wait()
 const reader=new w.FileReader()
 reader.readAsText(exported);await wait()
 assert(!reader.result.includes('192.0.2.1'));assert(!reader.result.includes('private.example'))
 assert.equal(JSON.parse(reader.result).stability.Median,30)
 console.log('Passed map, comparison, stability, review, themes, quick navigation, trends and private export')
 w.close()
})().catch(e=>{console.error(e);process.exit(1)})
