"""R20 deployed HTTPS QA acceptance. No real addresses, coupons, or external emails."""
import os,json,urllib.request,urllib.error,concurrent.futures,uuid
BASE='https://jaytree-mystery-vault-qa.jaytreebooks.workers.dev'
KEY=os.environ.pop('VAULT_QA_TOKEN')
RUN=uuid.uuid4().hex[:12]
def call(path,body=None,authorized=True,expected=200):
    headers={'Accept':'application/json'}
    if authorized:headers['Authorization']='Bearer '+KEY
    if body is not None:headers['Content-Type']='application/json'
    req=urllib.request.Request(BASE+path,data=None if body is None else json.dumps(body).encode(),headers=headers)
    try:
        with urllib.request.urlopen(req,timeout=20) as res:status=res.status;data=json.load(res)
    except urllib.error.HTTPError as e:
        with e:status=e.code;data=json.load(e)
    if status!=expected:raise AssertionError((path,status,expected,data.get('error')))
    return data
def session():
    a=call('/qa/session',{});return {k:a[k] for k in ('session','csrf')}
def confirmed(label,consent=False):
    s=session()
    a=call('/qa/entry',dict(s,email=f'{RUN}-{label}@example.invalid',consent=consent))
    assert a['state']=='pending'
    proof=a['fixtureProof']
    call('/qa/spin',s,expected=409)
    call('/qa/confirm',dict(s,proof=proof))
    call('/qa/confirm',dict(s,proof=proof),expected=409)
    return s
def main():
    assert call('/health',authorized=False)['version']=='R20'
    assert call('/api/mystery-vault/status',authorized=False)['open'] is False
    call('/api/mystery-vault/spin',{},authorized=False,expected=405)
    call('/qa/session',{},authorized=False,expected=404)
    print('PASS public HOLD and unauthorized QA denial',flush=True)
    # Use an ordinary non-deliverable invalid fixture domain to verify address guard.
    s=session();call('/qa/entry',dict(s,email='not-a-fixture@example.test',consent=False),expected=409)
    print('PASS fixture-only entry guard',flush=True)
    for draw,tier in [(0,'story'),(25,'ten'),(55,'fifteen'),(75,'twenty'),(87,'twentyfive'),(94,'dossier'),(98,'audiobook')]:
        s=confirmed(tier)
        if tier=='audiobook':
            with concurrent.futures.ThreadPoolExecutor(max_workers=6) as e:
                results=list(e.map(lambda _:call('/qa/spin',dict(s,fixtureDraw=draw)),range(12)))
            assert all(r==results[0] for r in results)
            a=results[0]
        else:a=call('/qa/spin',dict(s,fixtureDraw=draw))
        assert a['outcome']==tier and a['storyIncluded'] and 'code' not in a
        assert call('/qa/spin',dict(s,fixtureDraw=0))==a
        j=call('/qa/claim',s)
        assert j['reward']['tier']==tier and j['reward']['story_hash']
        assert bool(j['reward']['dossier_hash'])==(tier=='dossier')
        if tier in ('story','dossier'):assert j['reward']['code'] is None
        else:assert j['reward']['code'].startswith('TEST-NOT-REDEEMABLE-')
        call('/qa/claim',s,expected=409)
        if tier=='dossier':
            call('/qa/settle',dict(s,state='uncertain'))
            call('/qa/claim',s,expected=409)
            assert call('/qa/spin',s)['delivery']=='pending'
        else:
            call('/qa/settle',dict(s,state='sent',receipt='fixture-r20-'+tier))
            assert call('/qa/spin',s)['delivery']=='sent'
        print('PASS '+tier+' atomic award/outbox/replay'+(' (12 competing requests)' if tier=='audiobook' else ''),flush=True)
    for label in ('extra1','extra2'):
        s=confirmed(label)
        assert call('/qa/spin',dict(s,fixtureDraw=98))['outcome']=='audiobook'
    s=confirmed('stock-depleted')
    call('/qa/spin',dict(s,fixtureDraw=0),expected=409)
    print('PASS stock exhaustion pauses all new awards without reroll',flush=True)
    print('R20 HTTPS QA PASS (fixture provider receipts only)',flush=True)
if __name__=='__main__':main()
