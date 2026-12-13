"""Actual R14 browser + R18 SQLite loopback integration; fixture only."""
import tempfile,threading,time,json,subprocess,os
from pathlib import Path
import requests,websocket
from vault_ledger import *
from vault_http import Handler,make_server
R=Path(__file__).resolve().parent
WEB=R.parent/'R14_WebsiteIntegration_20261213'
class BrowserHandler(Handler):
 def do_GET(self):
    if not self.host_ok():return self.response(403,{'error':'HOST'})
    paths={'/mystery-vault.html':('mystery-vault.html','text/html'),'/mystery-vault.js':('mystery-vault.js','application/javascript')}
    if self.path not in paths:return super().do_GET()
    n,t=paths[self.path];b=(WEB/n).read_bytes()
    self.send_response(200);self.send_header('Content-Type',t+'; charset=utf-8');self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
 d=Path(d);l=Ledger(d/'ledger.db',b'q'*32,draw=lambda:98,assets={'story':R.parent/'R13_ReaderDelivery_20261213'/'The_Last_Checkout_Complete_Reader_Bundle.zip','dossier':R.parent/'ReaderEdition_v05_20261213'/'Last_Checkout_Reader_Dossier_R2.pdf'})
 for t in PAID_TIERS:
    l.add_fixture_stock(t,t,'GejHn','TEST-NOT-REDEEMABLE-QA-'+t.upper(),PERCENT[t],l.now()+86400)
 server=make_server(l);server.RequestHandlerClass=BrowserHandler;thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
 chrome=Path(os.environ['PROGRAMFILES'])/'Google/Chrome/Application/chrome.exe';profile=d/'profile'
 proc=subprocess.Popen([str(chrome),'--headless','--disable-gpu','--no-first-run','--disable-background-networking','--remote-debugging-port=0','--user-data-dir='+str(profile),server.origin+'/mystery-vault.html'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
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
            v=json.loads(ws.recv())
            if v.get('id')==mid:
                assert 'error' not in v,v
                return v.get('result',{})
    def ev(s):
        v=call('Runtime.evaluate',{'expression':s,'returnByValue':True})
        assert 'exceptionDetails' not in v,v
        return v['result'].get('value')
    def wait(s):
        for _ in range(60):
            try:
                if ev(s):return
            except AssertionError:pass
            time.sleep(.1)
        raise AssertionError(s)
    wait("typeof session!=='undefined' && btn.disabled && entry.hidden")
    l.set_qa_open(True);ev('refresh()');wait("session?.state==='new' && !entry.hidden")
    ev("$('email').value='browser@example.invalid';entry.requestSubmit()");wait("session?.state==='pending' && btn.disabled")
    with l.db() as c:token=json.loads(c.execute("SELECT payload FROM outbox WHERE kind='confirmation'").fetchone()[0])['confirmationToken']
    # Simulates mailbox possession only; no external email claim.
    ev("api('confirm',{token:"+json.dumps(token)+"}).then(applyStatus)");wait("session?.state==='confirmed' && !btn.disabled")
    call('Emulation.setDeviceMetricsOverride',{'width':320,'height':844,'deviceScaleFactor':1,'mobile':False})
    ev('motion.checked=true;btn.click()');wait("wheel.dataset.state==='complete'")
    assert ev("wheel.dataset.outcome==='audiobook' && btn.disabled && document.documentElement.scrollWidth<=innerWidth+1")
    with l.db() as c:
        assert c.execute('SELECT count(*) FROM awards').fetchone()[0]==1
        assert c.execute("SELECT count(*) FROM outbox WHERE kind='reward'").fetchone()[0]==1
    ev('refresh()');wait("btn.disabled && entry.hidden")
    print('PASS actual R14 spinner + R18 HTTP + SQLite; closed/entry/confirmation/award/mobile/replay; fixture mail and stock only')
 finally:
    if ws:ws.close()
    proc.terminate()
    try:proc.wait(timeout=8)
    except subprocess.TimeoutExpired:proc.kill();proc.wait()
    server.shutdown();server.server_close();thread.join()
