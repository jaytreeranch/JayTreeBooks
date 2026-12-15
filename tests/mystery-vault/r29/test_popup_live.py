"""Headless Chrome test of R29 preview. No public entry or browser side effects."""
import http.server,threading,tempfile,subprocess,time,json,os
from pathlib import Path
import requests,websocket
ROOT=Path(__file__).resolve().parent
class H(http.server.BaseHTTPRequestHandler):
 def log_message(self,*args):pass
 def do_GET(self):
    path=self.path.split('?')[0]
    if path in ('/cinematic-site-v2.js','/mystery-vault-popup.js'): b=(ROOT/path[1:]).read_bytes();mime='application/javascript'
    elif path=='/mystery-vault.html':b=(ROOT/path[1:]).read_bytes();mime='text/html'
    elif path in ('/','/audiobooks.html','/books.html'):
       b=b'<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1"></head><body><header>JayTree Books</header><main><section id="collection">Catalog</section></main><footer>Footer</footer><script src="/cinematic-site-v2.js" defer></script></body></html>';mime='text/html'
    else:self.send_error(404);return
    self.send_response(200);self.send_header('Content-Type',mime+'; charset=utf-8');self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(b)
server=http.server.ThreadingHTTPServer(('127.0.0.1',0),H)
thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
origin='http://127.0.0.1:'+str(server.server_port)
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
 profile=Path(tmp)/'profile';chrome=Path(os.environ['PROGRAMFILES'])/'Google/Chrome/Application/chrome.exe'
 proc=subprocess.Popen([str(chrome),'--headless','--disable-gpu','--no-first-run','--disable-background-networking','--remote-debugging-port=0','--user-data-dir='+str(profile),'about:blank'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
 ws=None
 try:
    for _ in range(100):
        if (profile/'DevToolsActivePort').exists():break
        time.sleep(.1)
    port=int((profile/'DevToolsActivePort').read_text().splitlines()[0]);tab=next(x for x in requests.get(f'http://127.0.0.1:{port}/json/list',timeout=5).json() if x['type']=='page')
    ws=websocket.create_connection(tab['webSocketDebuggerUrl'],suppress_origin=True,timeout=10);seq=0
    def call(method,params=None):
        global seq
        seq+=1;mid=seq;ws.send(json.dumps({'id':mid,'method':method,'params':params or {}}))
        while True:
            r=json.loads(ws.recv())
            if r.get('id')==mid:
                assert 'error' not in r,r
                return r.get('result',{})
    def ev(s):
        r=call('Runtime.evaluate',{'expression':s,'returnByValue':True})
        assert 'exceptionDetails' not in r,r
        return r['result'].get('value')
    def wait(s,seconds=8):
        deadline=time.monotonic()+seconds
        while time.monotonic()<deadline:
            try:
                if ev(s):return
            except AssertionError:pass
            time.sleep(.1)
        raise AssertionError(s)
    def nav(path):
        call('Page.navigate',{'url':'https://www.jaytreebooks.com'+path});wait('document.readyState==="complete" && location.pathname==='+json.dumps(path))
    call('Network.enable');call('Network.setBlockedURLs',{'urls':['*googletagmanager.com/*','*google-analytics.com/*','*analytics.google.com/*','*doubleclick.net/*']})
    nav('/home-v2.html');wait('!!document.getElementById("jtv-floating")')
    assert ev('!document.getElementById("jtv-popup").open')
    start=time.monotonic();wait('document.getElementById("jtv-popup").open',8)
    assert 3.0<time.monotonic()-start<8
    assert ev('document.querySelectorAll(".jtv-wheel path").length===7 && document.querySelectorAll(".jtv-legend li").length===7 && document.querySelector(".jtv-shell").textContent.includes("Entries are closed")')
    ev('document.querySelector(".jtv-close").click()');wait('!document.getElementById("jtv-popup").open')
    nav('/audiobooks.html');wait('!!document.getElementById("jtv-audiobook-promo")')
    assert ev('document.querySelector("#jtv-audiobook-promo").nextElementSibling.id==="collection" && !document.getElementById("jtv-floating")')
    time.sleep(5.5);assert ev('!document.getElementById("jtv-popup").open')
    ev('document.querySelector("#jtv-audiobook-promo button").click()');wait('document.getElementById("jtv-popup").open')
    call('Emulation.setDeviceMetricsOverride',{'width':320,'height':844,'deviceScaleFactor':1,'mobile':True})
    call('Emulation.setEmulatedMedia',{'features':[{'name':'prefers-reduced-motion','value':'reduce'}]})
    assert ev('document.documentElement.scrollWidth<=innerWidth+1 && document.querySelector(".jtv-dialog").getBoundingClientRect().width<=innerWidth && document.querySelector(".jtv-close").getBoundingClientRect().width>=40')
    ev('document.getElementById("jtv-demo-spin").click()');wait('document.getElementById("jtv-demo-status").textContent.includes("Preview complete")')
    assert ev('!document.querySelector(".jtv-shell form") && !document.getElementById("jtv-demo-spin").disabled')
    ev('document.querySelector(".jtv-close").click()');wait('!document.getElementById("jtv-popup").open')
    nav('/books.html');wait('!!document.getElementById("jtv-floating")');assert ev('!document.getElementById("jtv-popup").open')
    nav('/mystery-vault.html');wait('!!document.querySelector("[data-jtv-preview] .jtv-wheel")');assert ev('!document.querySelector("#jtv-popup") && !document.querySelector("#jtv-floating") && !document.querySelector("[data-jtv-preview] form")')
    print('PASS first visit 5s, returning navigation, audiobook above catalog, floating button, 320px, reduced-motion spin, dismiss, standalone preview, no prize/entry')
 finally:
    if ws:ws.close()
    proc.terminate()
    try:proc.wait(timeout=8)
    except subprocess.TimeoutExpired:proc.kill();proc.wait()
    server.shutdown();server.server_close();thread.join()
