"""Local browser contract test. Fixture service only, binds loopback, no live providers."""
import pathlib,tempfile,subprocess,time,json,os,requests,websocket,threading,http.server
R=pathlib.Path(__file__).resolve().parents[2]
state={'open':False,'state':'new','outcome':'story','bad':False,'requests':0}
def status():
 return {'campaign':'MV-20261213','open':state['open'],'fulfillmentReady':state['open'],'rulesReady':state['open'],'state':state['state'],'csrf':'fixture-only-csrf-token-not-production-1234'}
class Handler(http.server.BaseHTTPRequestHandler):
 def log_message(self,*args):pass
 def send(self,obj,code=200):
  b=json.dumps(obj).encode();self.send_response(code);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
 def do_GET(self):
  if self.path=='/api/mystery-vault/status':return self.send(status())
  names={'/mystery-vault.html':('mystery-vault.html','text/html; charset=utf-8'),'/mystery-vault.js':('mystery-vault.js','application/javascript')}
  if self.path not in names:return self.send_error(404)
  n,t=names[self.path];b=(R/n).read_bytes();self.send_response(200);self.send_header('Content-Type',t);self.end_headers();self.wfile.write(b)
 def do_POST(self):
  b=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
  assert self.headers['X-Vault-CSRF']==status()['csrf']
  state['requests']+=1
  if self.path.endswith('/entry') and state['state']=='new':
   assert b=={'email':'qa@example.invalid','marketingConsent':False}
   state['state']='pending';return self.send(status())
  if self.path.endswith('/spin') and state['state']=='confirmed':
   assert b=={},'client must not specify outcome'
   state['state']='awarded';return self.send({'campaign':'MV-20261213','recorded':not state['bad'],'storyIncluded':True,'outcome':state['outcome'],'delivery':'pending'})
  self.send({'error':'not eligible'},409)
server=http.server.ThreadingHTTPServer(('127.0.0.1',0),Handler)
threading.Thread(target=server.serve_forever,daemon=True).start()
url=f'http://127.0.0.1:{server.server_port}/mystery-vault.html'
chrome=pathlib.Path(os.environ['PROGRAMFILES'])/'Google/Chrome/Application/chrome.exe'
with tempfile.TemporaryDirectory(prefix='vault-r14-qc-',ignore_cleanup_errors=True) as t:
 d=pathlib.Path(t);p=subprocess.Popen([str(chrome),'--headless','--disable-gpu','--no-first-run','--disable-background-networking','--remote-debugging-port=0',f'--user-data-dir={d}',url],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);ws=None
 try:
  for _ in range(100):
   if (d/'DevToolsActivePort').exists():break
   time.sleep(.1)
  port=int((d/'DevToolsActivePort').read_text().splitlines()[0]);tab=next(x for x in requests.get(f'http://127.0.0.1:{port}/json/list',timeout=5).json() if x['type']=='page')
  ws=websocket.create_connection(tab['webSocketDebuggerUrl'],suppress_origin=True,timeout=10);seq=0
  def call(m,params=None):
   global seq
   seq+=1;mid=seq;ws.send(json.dumps({'id':mid,'method':m,'params':params or {}}))
   while True:
    v=json.loads(ws.recv())
    if v.get('id')==mid:
     assert 'error' not in v,v
     return v.get('result',{})
  def ev(e):
   v=call('Runtime.evaluate',{'expression':e,'returnByValue':True})
   assert 'exceptionDetails' not in v,v
   return v['result'].get('value')
  def wait(e,n=6):
   end=time.monotonic()+n
   while time.monotonic()<end:
    try:
     if ev(e):return
    except AssertionError:pass
    time.sleep(.1)
   raise AssertionError(e)
  def reload():
   call('Page.reload');time.sleep(.4);wait("document.readyState==='complete' && typeof levels!=='undefined'")
  wait("document.readyState==='complete' && typeof levels!=='undefined'")
  assert ev('btn.disabled && entry.hidden && session===null && levels.length===7 && levels.reduce((a,l)=>a+l.weight,0)===100')
  assert state['requests']==0;print('PASS closed default; no enrollment or spin')
  state.update(open=True,state='new');reload();wait("session?.state==='new' && !entry.hidden")
  ev("$('email').value='qa@example.invalid';entry.requestSubmit()")
  wait("session?.state==='pending' && btn.disabled && entry.hidden");assert state['requests']==1
  print('PASS optional consent false, pending confirmation cannot spin')
  call('Emulation.setEmulatedMedia',{'features':[{'name':'prefers-reduced-motion','value':'reduce'}]})
  for width in [1280,390,320]:
   call('Emulation.setDeviceMetricsOverride',{'width':width,'height':844,'deviceScaleFactor':1,'mobile':False})
   for tier in ['story','ten','fifteen','twenty','twentyfive','dossier','audiobook']:
    state.update(state='confirmed',outcome=tier);reload();wait("session?.state==='confirmed' && !btn.disabled")
    ev('btn.click()');wait("wheel.dataset.state==='complete'")
    assert ev(f"wheel.dataset.outcome==='{tier}' && btn.disabled && document.querySelectorAll('.wedge.won').length===1 && Math.abs(Math.sin((Number(wheel.dataset.angle)+levels.find(l=>l.id==='{tier}').mid)*Math.PI/360))<.0001")
    assert ev('document.documentElement.scrollWidth<=innerWidth+1')
   print(f'PASS {width}px: all seven server-assigned outcomes; no overflow; one spin')
  state.update(state='confirmed',outcome='audiobook');reload();wait("session?.state==='confirmed' && !btn.disabled")
  ev('motion.checked=false;btn.click()');begin=time.monotonic();wait("wheel.dataset.state==='spinning'");time.sleep(2);assert ev("wheel.dataset.state==='spinning' && parseFloat(progress.style.width)>0 && btn.disabled")
  wait("wheel.dataset.state==='complete'",12);elapsed=time.monotonic()-begin;assert 7.2<=elapsed<=11,elapsed
  print(f'PASS full animation {elapsed:.2f}s after explicit motion selection')
  state.update(state='confirmed',bad=True);reload();wait("session?.state==='confirmed'");ev('btn.click()');wait("wheel.dataset.state==='unverified' && btn.disabled && entry.hidden && session===null")
  print('PASS invalid award response fails closed; no prize claim')
 finally:
  if ws:ws.close()
  p.terminate()
  try:p.wait(timeout=8)
  except subprocess.TimeoutExpired:p.kill();p.wait()
  server.shutdown();server.server_close()
