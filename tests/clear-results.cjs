// Verify the clear dialog, stored confirmation choice, live reruns and native window titles.
const fs=require('fs'),{JSDOM}=require('../node_modules/.ui-verification/node_modules/jsdom')
const w=new JSDOM('<div id="root"></div><div id="app"></div>',{runScripts:'outside-only',url:'http://localhost/'}).window
w.__SIGNAL_NATIVE__=true;let calls=[]
const assert=require('assert'),d=w.document
let skip=false
w.HTMLDialogElement.prototype.showModal=function(){this.open=true}
w.HTMLDialogElement.prototype.close=function(){this.open=false}
w.fetch=async(p,o)=>{calls.push(p);return {ok:true,text:async()=>fs.readFileSync('LICENSE.txt','utf8'),json:async()=>p==='/profile'?{options:{dns_servers:[],ping_mode:'custom',speed_mode:'custom'},providers:{},resolvers:[]}:p==='/policy'?{accepted:true}:p==='/clear-preference'?{accepted:true,skip_clear:skip=JSON.parse(o.body).enabled}:p==='/origin'?[72.8,19.1]:p==='/beacon'?{count:3,protocol:'UDP',median:25}:p==='/sample'?{status:'PASS',details:{},target:'test'}:[]}}
w.eval(fs.readFileSync('web/app.js','utf8'))
// Allow React to process pending state, locate a labeled button, or inspect the shared confirmation dialog.
const wait=()=>new Promise(r=>setTimeout(r,120)),btn=t=>[...d.querySelectorAll('button')].find(b=>b.textContent.trim()===t),dialog=()=>d.querySelector('.clear-dialog')
;(async()=>{
for(let i=0;i<30&&(!btn('Run diagnostics')||btn('Run diagnostics').disabled);i++)await wait()
assert(!calls.includes('/origin')&&!calls.includes('/beacon'))
btn('Run diagnostics').click();await wait();assert(calls.includes('/sample'))
for(let i=0;i<30&&(btn('Run diagnostics').disabled||btn('Clear results').disabled);i++)await wait()
assert(!btn('Clear results').disabled)
calls=[]
btn('Run diagnostics').click();await wait();assert(dialog().open);btn('Cancel').click();await wait();assert(!calls.includes('/sample'));assert(!btn('Clear results').disabled)
btn('Settings').click();await wait();btn('Clear results').click();await wait();assert(dialog().open);dialog().querySelector('input').click();await wait();btn('Proceed').click();await wait();assert(skip);assert(btn('Clear results').disabled)
btn('Dashboard').click();await wait();btn('Run diagnostics').click();await wait();assert(calls.includes('/sample'));assert(!dialog().open)
btn('Settings').click();await wait();d.querySelector('main section input').click();await wait();assert(!skip)
btn('Dashboard').click();await wait();btn('Run live tests').click();await wait();assert(dialog().open);btn('Proceed').click();await wait();assert(btn('Stop live tests'));
assert.equal(d.title,'Signal · Dashboard · Live | Dark');btn('Pause').click();await wait();
assert.equal(d.title,'Signal · Dashboard · Paused | Dark');btn('Stop live tests').click();await wait();
assert.equal(d.title,'Signal · Dashboard | Dark')
btn('About').click();await wait()
const about=d.querySelector('.about-page')
assert(about.textContent.includes('Open source · GPLv3'))
const source=[...about.querySelectorAll('a')].find(a=>a.textContent==='Source code on GitHub')
assert.equal(source.href,'https://github.com/Ignosity/Signal-Diagnostics')
source.click();await wait();assert(calls.includes('/project-link'))
const license=about.querySelector('details')
license.open=true;await wait()
assert(license.querySelector('pre')?.textContent.includes('GNU GENERAL PUBLIC LICENSE'))
console.log('Passed title, rerun and clear flows, open-source About screen, and offline license');w.close()
})().catch(e=>{console.error(e);process.exit(1)})
