"""Loopback-only HTTP adapter. No public deployment or actual provider transport."""
import json,re
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from http.cookies import SimpleCookie
from vault_ledger import Ledger,Gate
def make_server(ledger,port=0):
    server=ThreadingHTTPServer(('127.0.0.1',port),Handler)
    server.ledger=ledger
    server.origin='http://127.0.0.1:'+str(server.server_port)
    return server
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def response(self,code,obj,token=None):
        b=json.dumps(obj,separators=(',',':')).encode()
        self.send_response(code);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(b)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff')
        if token:self.send_header('Set-Cookie','vaultqa='+token+'; Path=/api/mystery-vault/; HttpOnly; SameSite=Strict; Max-Age=86400')
        self.end_headers();self.wfile.write(b)
    def raw(self):
        c=SimpleCookie();c.load(self.headers.get('Cookie',''))
        return c['vaultqa'].value if 'vaultqa' in c else None
    def host_ok(self):return self.headers.get('Host')==self.server.origin.split('://')[1]
    def do_GET(self):
        if not self.host_ok():return self.response(403,{'error':'HOST'})
        if self.path!='/api/mystery-vault/status':return self.response(404,{'error':'NOT_FOUND'})
        try:
            token,status=self.server.ledger.session(self.raw())
            self.response(200,status,token)
        except Exception:self.response(503,{'error':'UNAVAILABLE'})
    def do_POST(self):
        if not self.host_ok() or self.headers.get('Origin')!=self.server.origin:return self.response(403,{'error':'ORIGIN'})
        if self.headers.get('Content-Type','').split(';')[0]!='application/json':return self.response(415,{'error':'CONTENT_TYPE'})
        try:
            size=int(self.headers.get('Content-Length','0'))
            if not 0<size<=4096:return self.response(413,{'error':'SIZE'})
            b=json.loads(self.rfile.read(size));csrf=self.headers.get('X-Vault-CSRF');raw=self.raw();l=self.server.ledger
            if not isinstance(b,dict):raise Gate('BODY')
            if self.path=='/api/mystery-vault/entry' and set(b)=={'email','marketingConsent'}:result=l.request_entry(raw,csrf,b['email'],b['marketingConsent'])
            elif self.path=='/api/mystery-vault/confirm' and set(b)=={'token'}:result=l.confirm(raw,csrf,b['token'])
            elif self.path=='/api/mystery-vault/spin' and not b:result=l.spin(raw,csrf)
            else:raise Gate('REQUEST')
            self.response(200,result)
        except Gate as e:self.response(409,{'error':str(e)})
        except (ValueError,TypeError):self.response(400,{'error':'INVALID_REQUEST'})
        except Exception:self.response(503,{'error':'UNAVAILABLE'})
