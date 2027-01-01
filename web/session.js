export const groups = [
 ['Workspace', ['Overview','Network health','Website check','Game Ping','Trends','Run history']],
 ['Network tests', ['Interfaces','Ping','Stability','Bufferbloat','DNS','TCP','Web','Speed','Traceroute']],
 ['Local tools', ['Connections','Wi-Fi','DHCP','Subnet']],
 ['Preferences', ['Settings','About']]
];
export const native = window.__SIGNAL_NATIVE__ === true;
export const footer = 'Authorized Diagnostic Use Only - Executed by User';
/**
 * Read JSON from a local API route or POST a supplied body as JSON.
 * Accepts an AbortSignal. Preserves cancellation and turns unavailable or non-OK responses into readable errors.
 */
export async function request(path,body,signal){
 let response;
 try{response=await fetch(path,body===undefined?{signal}:{signal,method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});}
 catch(e){if(e.name==='AbortError')throw e;throw Error('Local service disconnected. Reopen the launcher.')}
 let value;try{value=await response.json()}catch{throw Error('Invalid local service response. Reopen the launcher.')}
 if(!response.ok)throw Error(typeof value==='string'?value:'Diagnostic request failed');
 return value;
}
