"""Mystery Vault R18: durable local service core. Private QA mode only.

No provider access, public listener, live inventory, or external mail.
"""
import hashlib,hmac,secrets,sqlite3,time,re,json
from contextlib import contextmanager
from pathlib import Path

CAMPAIGN='MV-20261213'
LEVELS=(('story',25,0),('ten',30,10),('fifteen',20,15),('twenty',12,20),('twentyfive',7,25),('dossier',4,0),('audiobook',2,100))
PERCENT={x:z for x,y,z in LEVELS}
PAID_TIERS=tuple(x for x,y,z in LEVELS if z)
CATALOG={'GejHn','OPaGw','q3GfL','Zf7tv','0BeoF','EWc5q'}
ASSETS={'story':'eb956562cd2347b2112077582a1bdaf3c0b07c32f1733913fad21e9a5db31e9f','dossier':'44b685277be8766e90004ec0745f76345084e2ec7126ce2e7ecda397b9fd7ae6'}
class Gate(Exception):pass
def require(ok,code):
    if not ok:raise Gate(code)
def pick(n):
    require(type(n) is int and 0<=n<100,'DRAW')
    for tier,weight,_ in LEVELS:
        if n<weight:return tier
        n-=weight
def digest(data):return hashlib.sha256(data).hexdigest()
def random_token():return secrets.token_hex(32)
def valid_token(s):return isinstance(s,str) and re.fullmatch(r'[0-9a-f]{64}',s) is not None
class Ledger:
    def __init__(self,path,key,*,mode='qa',clock=time.time,draw=lambda:secrets.randbelow(100),assets=None):
        require(mode=='qa','LIVE_DISABLED')
        require(isinstance(key,bytes) and len(key)>=32,'KEY')
        self.path=str(path);self.key=key;self.clock=clock;self.draw=draw;self.assets=assets or {}
        with self.db() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS sessions(id TEXT PRIMARY KEY,csrf TEXT NOT NULL,identity TEXT,confirmed INTEGER NOT NULL DEFAULT 0,expires INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS identities(id TEXT PRIMARY KEY,email TEXT NOT NULL,consent INTEGER NOT NULL CHECK(consent IN(0,1)),created INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS challenges(token TEXT PRIMARY KEY,session TEXT NOT NULL UNIQUE REFERENCES sessions(id),identity TEXT NOT NULL REFERENCES identities(id),expires INTEGER NOT NULL,used INTEGER NOT NULL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS inventory(id TEXT PRIMARY KEY,tier TEXT NOT NULL,product TEXT NOT NULL,code TEXT UNIQUE NOT NULL,percent INTEGER NOT NULL,expires INTEGER NOT NULL,assigned TEXT UNIQUE REFERENCES identities(id));
            CREATE TABLE IF NOT EXISTS awards(identity TEXT PRIMARY KEY REFERENCES identities(id),tier TEXT NOT NULL,inventory TEXT UNIQUE REFERENCES inventory(id),created INTEGER NOT NULL,story_hash TEXT NOT NULL,dossier_hash TEXT);
            CREATE TABLE IF NOT EXISTS outbox(id TEXT PRIMARY KEY,kind TEXT NOT NULL,identity TEXT NOT NULL REFERENCES identities(id),payload TEXT NOT NULL,state TEXT NOT NULL DEFAULT 'pending' CHECK(state IN('pending','sending','sent','uncertain')),attempts INTEGER NOT NULL DEFAULT 0,receipt TEXT);
            CREATE TABLE IF NOT EXISTS gate(id INTEGER PRIMARY KEY CHECK(id=1),enabled INTEGER NOT NULL DEFAULT 0);
            INSERT OR IGNORE INTO gate VALUES(1,0);
            """)
    @contextmanager
    def db(self,write=False):
        c=sqlite3.connect(self.path,timeout=10,isolation_level=None)
        c.row_factory=sqlite3.Row
        c.execute('PRAGMA foreign_keys=ON');c.execute('PRAGMA busy_timeout=10000')
        try:
            if write:c.execute('BEGIN IMMEDIATE')
            yield c
            if write:c.execute('COMMIT')
        except:
            if write and c.in_transaction:c.execute('ROLLBACK')
            raise
        finally:c.close()
    def now(self):return int(self.clock())
    def mac(self,kind,s):return hmac.new(self.key,(kind+':'+s).encode(),hashlib.sha256).hexdigest()
    def check_assets(self):
        return all(k in self.assets and Path(self.assets[k]).is_file() and digest(Path(self.assets[k]).read_bytes())==v for k,v in ASSETS.items())
    def set_qa_open(self,enabled):
        require(type(enabled) is bool,'GATE')
        if enabled:require(self.check_assets(),'ASSETS')
        with self.db(True) as c:c.execute('UPDATE gate SET enabled=? WHERE id=1',(int(enabled),))
    def add_fixture_stock(self,id,tier,product,code,percent,expires,uses=1):
        require(tier in PAID_TIERS and percent==PERCENT[tier] and uses==1 and product in CATALOG,'STOCK_SCOPE')
        require(isinstance(code,str) and re.fullmatch(r'TEST-NOT-REDEEMABLE-[A-Z0-9-]{4,48}',code),'FIXTURE_ONLY')
        require(type(expires) is int and expires>self.now(),'EXPIRED')
        with self.db(True) as c:c.execute('INSERT INTO inventory(id,tier,product,code,percent,expires) VALUES(?,?,?,?,?,?)',(id,tier,product,code,percent,expires))
    def ready(self,c):
        stock={r[0] for r in c.execute('SELECT DISTINCT tier FROM inventory WHERE assigned IS NULL AND expires>?',(self.now()+3600,))}
        return bool(c.execute('SELECT enabled FROM gate WHERE id=1').fetchone()[0]) and set(PAID_TIERS)<=stock and self.check_assets()
    def session(self,raw=None):
        with self.db(True) as c:
            if valid_token(raw):
                r=c.execute('SELECT * FROM sessions WHERE id=? AND expires>?',(self.mac('session',raw),self.now())).fetchone()
                if r:return raw,self.status_row(c,r)
            raw=random_token();sid=self.mac('session',raw);csrf=random_token()
            c.execute('INSERT INTO sessions(id,csrf,expires) VALUES(?,?,?)',(sid,csrf,self.now()+86400))
            return raw,self.status_row(c,c.execute('SELECT * FROM sessions WHERE id=?',(sid,)).fetchone())
    def status_row(self,c,r):
        award=c.execute('SELECT 1 FROM awards WHERE identity=?',(r['identity'],)).fetchone() if r['confirmed'] else None
        state='awarded' if award else 'confirmed' if r['confirmed'] else 'pending' if r['identity'] else 'new'
        open_=self.ready(c)
        return {'campaign':CAMPAIGN,'open':open_,'fulfillmentReady':open_,'rulesReady':open_,'state':state,'csrf':r['csrf'],'qaOnly':True}
    def auth(self,c,raw,csrf):
        require(valid_token(raw) and valid_token(csrf),'SESSION')
        r=c.execute('SELECT * FROM sessions WHERE id=? AND expires>?',(self.mac('session',raw),self.now())).fetchone()
        require(r and hmac.compare_digest(r['csrf'],csrf),'SESSION')
        return r
    def request_entry(self,raw,csrf,email,consent):
        require(type(consent) is bool,'CONSENT')
        require(isinstance(email,str) and len(email)<=254,'EMAIL')
        email=email.strip().lower()
        require(re.fullmatch(r'[-a-z0-9._+]{1,64}@example\.invalid',email),'FIXTURE_EMAIL_ONLY')
        identity=self.mac('identity',email)
        with self.db(True) as c:
            s=self.auth(c,raw,csrf)
            require(self.ready(c),'CLOSED')
            require(not s['identity'],'ALREADY_REQUESTED')
            # First entry preserves original consent; subsequent requests cannot overwrite it.
            c.execute('INSERT OR IGNORE INTO identities VALUES(?,?,?,?)',(identity,email,int(consent),self.now()))
            # Limit outstanding confirmation sends per mailbox to one per 10 minutes.
            last=c.execute('SELECT MAX(expires) FROM challenges WHERE identity=?',(identity,)).fetchone()[0]
            require(last is None or last<=self.now(),'CHALLENGE_RATE')
            token=random_token();token_hash=self.mac('confirmation',token)
            c.execute('UPDATE sessions SET identity=? WHERE id=?',(identity,s['id']))
            c.execute('INSERT INTO challenges VALUES(?,?,?,?,0)',(token_hash,s['id'],identity,self.now()+600))
            payload={'confirmationToken':token,'email':email,'qaOnly':True}
            c.execute('INSERT INTO outbox(id,kind,identity,payload) VALUES(?,?,?,?)',('confirm:'+s['id'],'confirmation',identity,json.dumps(payload)))
            return self.status_row(c,c.execute('SELECT * FROM sessions WHERE id=?',(s['id'],)).fetchone())
    def confirm(self,raw,csrf,token):
        require(valid_token(token),'CONFIRMATION')
        with self.db(True) as c:
            s=self.auth(c,raw,csrf)
            x=c.execute('SELECT * FROM challenges WHERE token=?',(self.mac('confirmation',token),)).fetchone()
            require(x and x['session']==s['id'] and x['identity']==s['identity'] and x['expires']>self.now() and not x['used'],'CONFIRMATION')
            c.execute('UPDATE challenges SET used=1 WHERE token=?',(x['token'],))
            c.execute('UPDATE sessions SET confirmed=1 WHERE id=?',(s['id'],))
            return self.status_row(c,c.execute('SELECT * FROM sessions WHERE id=?',(s['id'],)).fetchone())
    def spin(self,raw,csrf):
        with self.db(True) as c:
            s=self.auth(c,raw,csrf);require(s['confirmed']==1,'CONFIRMATION_REQUIRED')
            i=s['identity']
            old=c.execute('SELECT * FROM awards WHERE identity=?',(i,)).fetchone()
            if old:return self.award_response(c,old)
            require(self.ready(c),'CLOSED')
            tier=pick(self.draw());stock=None
            if tier in PAID_TIERS:
                stock=c.execute('SELECT * FROM inventory WHERE tier=? AND assigned IS NULL AND expires>? ORDER BY id LIMIT 1',(tier,self.now()+3600)).fetchone()
                require(stock,'STOCK')
                require(c.execute('UPDATE inventory SET assigned=? WHERE id=? AND assigned IS NULL',(i,stock['id'])).rowcount==1,'STOCK')
            c.execute('INSERT INTO awards VALUES(?,?,?,?,?,?)',(i,tier,stock['id'] if stock else None,self.now(),ASSETS['story'],ASSETS['dossier'] if tier=='dossier' else None))
            payload={'qaOnly':True,'tier':tier,'storyHash':ASSETS['story'],'dossierHash':ASSETS['dossier'] if tier=='dossier' else None,'bonus':{'product':stock['product'],'percent':stock['percent'],'code':stock['code']} if stock else None}
            c.execute('INSERT INTO outbox(id,kind,identity,payload) VALUES(?,?,?,?)',('award:'+i,'reward',i,json.dumps(payload)))
            return self.award_response(c,c.execute('SELECT * FROM awards WHERE identity=?',(i,)).fetchone())
    def award_response(self,c,r):
        o=c.execute('SELECT state FROM outbox WHERE id=?',('award:'+r['identity'],)).fetchone()
        require(o,'OUTBOX')
        return {'campaign':CAMPAIGN,'recorded':True,'storyIncluded':True,'outcome':r['tier'],'delivery':'sent' if o['state']=='sent' else 'pending','qaOnly':True}
    def claim(self,id):
        with self.db(True) as c:
            require(c.execute("UPDATE outbox SET state='sending',attempts=attempts+1 WHERE id=? AND state='pending'",(id,)).rowcount==1,'CLAIM')
            return dict(c.execute('SELECT * FROM outbox WHERE id=?',(id,)).fetchone())
    def settle(self,id,*,accepted=False,receipt=None,uncertain=False):
        require(not accepted or isinstance(receipt,str) and bool(receipt),'RECEIPT')
        require(not (accepted and uncertain),'STATE')
        with self.db(True) as c:
            require(c.execute("UPDATE outbox SET state=?,receipt=? WHERE id=? AND state='sending'",('sent' if accepted else 'uncertain' if uncertain else 'pending',receipt,id)).rowcount==1,'CLAIM')
    def recover_interrupted(self):
        # An interrupted provider send must be reconciled, never auto-resent.
        with self.db(True) as c:return c.execute("UPDATE outbox SET state='uncertain' WHERE state='sending'").rowcount
