"""Offline browser layout check. Uses a standalone, ephemeral Brave profile."""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
import tempfile,subprocess,threading,json,sys

HTML="""<!doctype html><meta charset="utf-8"><body><script>
(async()=>{
const results=[];
for(const [width,height] of [[1920,1080],[1366,768],[1180,800],[900,950],[420,800]]){
const frame=document.createElement('iframe')
frame.width=width;frame.height=height
frame.srcdoc='<link rel="stylesheet" href="/style.css"><div id="root"></div><script>window.fetch=async (p,o)=>({ok:true,json:async()=>p==="/profile"?{options:{dns_servers:[],timeout:4,speed_mode:"custom",ping_mode:"custom"},providers:{},resolvers:[],health:{peers:{},events:[],rate:100}}:p==="/policy"?{accepted:true}:p==="/origin"?[72,19]:p==="/beacon"?{median:45,checks:[],protocol:"ICMP",count:3}:p==="/sample"?{test:JSON.parse(o.body).name,status:"PASS",details:{download_mbps:60,upload_mbps:12}}:[]})<\\/script><script src="/app.js"><\\/script>'
document.body.append(frame)
await new Promise(r=>frame.onload=r)
const d=frame.contentDocument
for(const mode of ['Dashboard','Charts','Game Ping','Stability','Settings','Trends']){
await new Promise(r=>setTimeout(r,100))
if(mode==='Charts'){
 const btn=text=>[...d.querySelectorAll('main button,dialog button')].find(b=>b.textContent===text)
 btn('Run diagnostics').click()
 await new Promise(r=>setTimeout(r,80))
 if(d.querySelector('.clear-dialog').open)btn('Proceed').click()
 await new Promise(r=>setTimeout(r,280))
 const select=d.querySelector('[aria-label="Chart type"]')
 select.value='Bars'
 select.dispatchEvent(new frame.contentWindow.Event('change',{bubbles:true}))
 await new Promise(r=>setTimeout(r,140))
 const plot=d.querySelector('.history-panel .measurement-chart')
 const bars=plot.querySelectorAll('.chart-bar')
 const bounds=plot.getBoundingClientRect()
 if(bars.length!==2||Array.from(bars).some(bar=>bar.getBoundingClientRect().left<bounds.left||bar.getBoundingClientRect().right>bounds.right))throw Error('Bars clipped at '+width)
} else if(mode!=='Dashboard')[...d.querySelectorAll('nav button')].find(b=>b.textContent===mode).click()
await new Promise(r=>setTimeout(r,100))
const plane=d.querySelector('.map-plane')
let error=0
if(plane){
const matrix=plane.querySelector('svg').getScreenCTM()
error=Math.max(...[...plane.querySelectorAll('button')].map(b=>{
 const rect=b.getBoundingClientRect()
 const point=new DOMPoint(parseFloat(b.style.left)*9,parseFloat(b.style.top)*3.6).matrixTransform(matrix)
 return Math.hypot(point.x-rect.x-rect.width/2,point.y-rect.y-rect.height/2)
}))
}else if(['Dashboard','Game Ping'].includes(mode)){throw Error('No map')}
const dx=d.documentElement.scrollWidth-width,dy=d.documentElement.scrollHeight-height
if(dx>1||error>.1||mode==='Dashboard'&&width>1000&&dy>1)results.push([mode,width,dx,dy,error])
}
frame.remove()
}
fetch('/result',{method:'POST',body:JSON.stringify(results)})
})().catch(e=>fetch('/result',{method:'POST',body:String(e)}))
</script>"""
done=threading.Event()
class Handler(BaseHTTPRequestHandler):
    """Serve isolated layout fixtures and collect geometry assertions from the browser."""
    def log_message(self,*args):
        """Suppress routine access logging during the headless layout check."""
        pass
    def do_GET(self):
        """Serve the fixture page, bundled JS, CSS or a local font over loopback."""
        if self.path=='/':
            data=HTML.encode()
        elif self.path in ['/app.js','/style.css','/mono.woff2','/inter.woff2']:
            data=Path('web'+self.path).read_bytes()
        else:return self.send_error(404)
        self.send_response(200)
        self.send_header('Content-Type','text/css' if self.path.endswith('css') else 'application/javascript' if self.path.endswith('js') else 'text/html')
        self.end_headers()
        self.wfile.write(data)
    def do_POST(self):
        """Store the browser's test payload and signal that rendering checks are complete."""
        self.server.results=self.rfile.read(int(self.headers['Content-Length'])).decode()
        self.send_response(204)
        self.end_headers()
        done.set()

if __name__=='__main__':
    with ThreadingHTTPServer(('127.0.0.1',0),Handler) as server, tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp:
        threading.Thread(target=server.serve_forever,daemon=True).start()
        p=subprocess.Popen([r'C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe','--headless=new','--no-first-run','--disable-background-networking','--disable-extensions','--user-data-dir='+temp,'http://127.0.0.1:'+str(server.server_port)],creationflags=subprocess.CREATE_NO_WINDOW)
        try:
            assert done.wait(20)
            print('Layout exceptions:',server.results)
            assert server.results=='[]'
        finally:
            p.terminate()
            p.wait(5)
            server.shutdown()
