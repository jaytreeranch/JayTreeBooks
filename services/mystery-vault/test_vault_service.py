import unittest,tempfile,threading,json,urllib.request,urllib.error,http.cookiejar,concurrent.futures
from pathlib import Path
from vault_ledger import *
from vault_http import make_server
R=Path(__file__).resolve().parent
ASSET_PATHS={'story':R.parent/'R13_ReaderDelivery_20261213'/'The_Last_Checkout_Complete_Reader_Bundle.zip','dossier':R.parent/'ReaderEdition_v05_20261213'/'Last_Checkout_Reader_Dossier_R2.pdf'}
class Tests(unittest.TestCase):
 def setUp(self):
    self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
    self.t=1800000000;self.n=0
    self.path=Path(self.tmp.name)/'ledger.db'
    self.l=Ledger(self.path,b'x'*32,clock=lambda:self.t,draw=lambda:self.n,assets=ASSET_PATHS)
    for i,t in enumerate(PAID_TIERS):
        for j in range(2):self.l.add_fixture_stock(f'{t}-{j}',t,'GejHn',f'TEST-NOT-REDEEMABLE-{t.upper()}-{j}',PERCENT[t],self.t+86400)
    self.l.set_qa_open(True)
 def confirm(self,email='reader@example.invalid',consent=False):
    raw,s=self.l.session();csrf=s['csrf'];self.l.request_entry(raw,csrf,email,consent)
    with self.l.db() as c:
        r=c.execute('SELECT payload FROM outbox WHERE id=?',('confirm:'+self.l.mac('session',raw),)).fetchone()
        token=json.loads(r['payload'])['confirmationToken']
    self.l.confirm(raw,csrf,token);return raw,csrf,token
 def test_exact_weights(self):
    self.assertEqual({t:sum(pick(i)==t for i in range(100)) for t,_,_ in LEVELS},{t:w for t,w,_ in LEVELS})
 def test_assets(self):self.assertTrue(self.l.check_assets())
 def test_live_disabled(self):
    with self.assertRaisesRegex(Gate,'LIVE_DISABLED'):Ledger(self.path,b'x'*32,mode='live')
 def test_default_closed(self):
    self.l.set_qa_open(False);raw,s=self.l.session();self.assertFalse(s['open'])
    with self.assertRaisesRegex(Gate,'CLOSED'):self.l.request_entry(raw,s['csrf'],'a@example.invalid',False)
 def test_unconfirmed_csrf(self):
    raw,s=self.l.session()
    with self.assertRaisesRegex(Gate,'CONFIRMATION_REQUIRED'):self.l.spin(raw,s['csrf'])
    with self.assertRaisesRegex(Gate,'SESSION'):self.l.spin(raw,'0'*64)
 def test_all_rewards(self):
    for i,(t,w,p) in enumerate(LEVELS):
        self.n=sum(x[1] for x in LEVELS[:i]);raw,csrf,_=self.confirm(f'a{i}@example.invalid',i%2==0)
        result=self.l.spin(raw,csrf);self.assertEqual(result['outcome'],t);self.assertTrue(result['storyIncluded']);self.assertNotIn('code',json.dumps(result))
        with self.l.db() as c:
            a=c.execute('SELECT * FROM awards WHERE identity=?',(self.l.mac('identity',f'a{i}@example.invalid'),)).fetchone()
            self.assertEqual(a['story_hash'],ASSETS['story']);self.assertEqual(a['dossier_hash'],ASSETS['dossier'] if t=='dossier' else None)
            self.assertEqual(bool(a['inventory']),bool(p))
 def test_concurrent_replay(self):
    self.n=98;raw,csrf,_=self.confirm()
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as e:results=list(e.map(lambda _:self.l.spin(raw,csrf),range(12)))
    self.assertTrue(all(r==results[0] for r in results))
    with self.l.db() as c:
        self.assertEqual(c.execute('SELECT count(*) FROM awards').fetchone()[0],1)
        self.assertEqual(c.execute("SELECT count(*) FROM outbox WHERE kind='reward'").fetchone()[0],1)
        self.assertEqual(c.execute('SELECT count(*) FROM inventory WHERE assigned IS NOT NULL').fetchone()[0],1)
 def test_restart_same_award(self):
    raw,csrf,_=self.confirm();self.n=98;a=self.l.spin(raw,csrf)
    other=Ledger(self.path,b'x'*32,clock=lambda:self.t,draw=lambda:0,assets=ASSET_PATHS);self.assertEqual(other.spin(raw,csrf),a)
 def test_consent_and_duplicate_mailbox(self):
    raw,csrf,_=self.confirm('Reader@example.invalid',False);a=self.l.spin(raw,csrf)
    self.t+=601
    raw2,csrf2,_=self.confirm('reader@example.invalid',True);self.n=99;self.assertEqual(self.l.spin(raw2,csrf2),a)
    with self.l.db() as c:self.assertEqual(c.execute('SELECT consent FROM identities').fetchone()[0],0)
 def test_proof_binding_and_expiry(self):
    raw,csrf,_=self.confirm()
    # A different session cannot use the first session's confirmation token.
    other,s=self.l.session()
    with self.assertRaisesRegex(Gate,'CONFIRMATION'):self.l.confirm(other,s['csrf'],'0'*64)
    third,st=self.l.session();self.l.request_entry(third,st['csrf'],'b@example.invalid',False)
    with self.l.db() as c:token=json.loads(c.execute('SELECT payload FROM outbox WHERE id=?',('confirm:'+self.l.mac('session',third),)).fetchone()[0])['confirmationToken']
    self.t+=601
    with self.assertRaisesRegex(Gate,'CONFIRMATION'):self.l.confirm(third,st['csrf'],token)
 def test_no_reroll_stock_exhaustion(self):
    self.n=98
    for i in range(2):
        raw,csrf,_=self.confirm(f'b{i}@example.invalid');self.l.spin(raw,csrf)
    raw,s=self.l.session();self.assertFalse(s['open'])
 def test_stock_guard(self):
    with self.assertRaisesRegex(Gate,'STOCK_SCOPE'):self.l.add_fixture_stock('x','ten','bundle','TEST-NOT-REDEEMABLE-FAKE',10,self.t+10000)
    with self.assertRaisesRegex(Gate,'FIXTURE_ONLY'):self.l.add_fixture_stock('x','ten','GejHn','REALCODE',10,self.t+10000)
 def test_outbox_uncertain(self):
    raw,csrf,_=self.confirm();self.l.spin(raw,csrf);id='award:'+self.l.mac('identity','reader@example.invalid')
    self.l.claim(id);self.assertEqual(self.l.recover_interrupted(),1)
    with self.assertRaisesRegex(Gate,'CLAIM'):self.l.claim(id)
    self.assertEqual(self.l.spin(raw,csrf)['delivery'],'pending')
 def test_outbox_receipt(self):
    raw,csrf,_=self.confirm();self.l.spin(raw,csrf);id='award:'+self.l.mac('identity','reader@example.invalid')
    self.l.claim(id)
    with self.assertRaisesRegex(Gate,'RECEIPT'):self.l.settle(id,accepted=True)
    self.l.settle(id,accepted=True,receipt='fixture-provider-receipt')
    self.assertEqual(self.l.spin(raw,csrf)['delivery'],'sent')
 def test_http_actual_loopback(self):
    server=make_server(self.l);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    try:
        jar=http.cookiejar.CookieJar();client=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar));base=server.origin+'/api/mystery-vault/'
        def call(path,body=None,origin=None,csrf=None):
            req=urllib.request.Request(base+path,data=json.dumps(body).encode() if body is not None else None,headers={'Content-Type':'application/json','Origin':origin or server.origin,'X-Vault-CSRF':csrf or ''})
            with client.open(req,timeout=5) as x:return json.load(x)
        s=call('status');self.assertTrue(s['qaOnly'])
        with self.assertRaises(urllib.error.HTTPError) as e:call('entry',{'email':'test@example.invalid','marketingConsent':False},origin='https://example.invalid',csrf=s['csrf'])
        self.assertEqual(e.exception.code,403)
        s=call('entry',{'email':'test@example.invalid','marketingConsent':False},csrf=s['csrf']);self.assertEqual(s['state'],'pending')
        with self.l.db() as c:token=json.loads(c.execute("SELECT payload FROM outbox WHERE kind='confirmation'").fetchone()[0])['confirmationToken']
        s=call('confirm',{'token':token},csrf=s['csrf']);self.assertEqual(s['state'],'confirmed')
        with self.assertRaises(urllib.error.HTTPError):call('spin',{'outcome':'audiobook'},csrf=s['csrf'])
        a=call('spin',{},csrf=s['csrf']);self.assertTrue(a['recorded']);self.assertEqual(a['outcome'],'story')
        self.assertEqual(call('spin',{},csrf=s['csrf']),a)
    finally:server.shutdown();server.server_close();thread.join()
if __name__=='__main__':unittest.main(verbosity=2)
