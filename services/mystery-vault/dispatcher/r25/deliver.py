"""R25 local delivery executor for scoped cloud fixture jobs only."""
import sys,json,re,sqlite3,ssl,imaplib,time
from pathlib import Path
from contextlib import closing
from email.parser import BytesParser
from email.policy import SMTP
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'R22_GmailTransport_20261214'))
from gmail_transport import HOME,dpapi,open_smtp,verify_mime,qa_message,QA_RECIPIENT,TIERS,CATALOG,utc
STORY='eb956562cd2347b2112077582a1bdaf3c0b07c32f1733913fad21e9a5db31e9f'
DOSSIER='44b685277be8766e90004ec0745f76345084e2ec7126ce2e7ecda397b9fd7ae6'
def build(job):
    identity=job.get('identity','')
    if not re.fullmatch('[0-9a-f]{64}',identity) or job.get('id')!='award:'+identity or job.get('state')!='sending':
        raise ValueError('JOB')
    tier=job.get('tier')
    if tier not in TIERS or job.get('story_hash')!=STORY or job.get('dossier_hash')!=(DOSSIER if tier=='dossier' else None):
        raise ValueError('ASSET_SCOPE')
    if TIERS[tier]:
        if job.get('product') not in CATALOG or job.get('percent')!=TIERS[tier] or not re.fullmatch('TEST-NOT-REDEEMABLE-[A-Z0-9-]{1,35}',job.get('code') or ''):
            raise ValueError('FIXTURE_SCOPE')
        kw={'product':job['product'],'code':job['code']}
    else:
        if any(job.get(k) is not None for k in ('product','percent','code')):raise ValueError('UNEXPECTED_STOCK')
        kw={}
    m=BytesParser(policy=SMTP).parsebytes(qa_message(tier,run='R25-cloud',**kw))
    mid='<vault-r25-'+identity+'@jaytreebooks.com>'
    m.replace_header('Message-ID',mid)
    raw=m.as_bytes();verify_mime(raw,tier)
    return raw,mid
def readback(job,mid,secret):
    with imaplib.IMAP4_SSL('imap.gmail.com',993,ssl_context=ssl.create_default_context(),timeout=15) as c:
        c.login(QA_RECIPIENT,secret)
        if c.select('INBOX',readonly=True)[0]!='OK':raise RuntimeError('INBOX')
        status,data=c.uid('search',None,'HEADER','Message-ID','"'+mid+'"')
        if status!='OK':raise RuntimeError('SEARCH')
        ids=data[0].split()
        if not ids:return False
        if len(ids)!=1:raise RuntimeError('DUPLICATE_MESSAGE')
        status,data=c.uid('fetch',ids[0],'(BODY.PEEK[])')
        if status!='OK':raise RuntimeError('FETCH')
        raw=next(x[1] for x in data if isinstance(x,tuple))
        verify_mime(raw,job['tier'])
        body=BytesParser(policy=SMTP).parsebytes(raw).get_body(preferencelist=('plain',)).get_content()
        if TIERS[job['tier']] and ('NONREDEEMABLE TEST CODE: '+job['code'] not in body or 'https://payhip.com/b/'+job['product'] not in body):
            raise ValueError('PAYLOAD')
        return True
def process(job,mode):
    raw,mid=build(job);secret=dpapi((HOME/'gmail-app-password.dpapi').read_bytes(),False).decode('ascii')
    with closing(sqlite3.connect(HOME/'r25-dispatch.sqlite',timeout=10)) as c:
        c.execute('CREATE TABLE IF NOT EXISTS intent (id TEXT PRIMARY KEY,mid TEXT NOT NULL,state TEXT NOT NULL,utc TEXT NOT NULL)')
        c.commit()
        row=c.execute('SELECT state,mid FROM intent WHERE id=?',(job['id'],)).fetchone()
        if row and row[1]!=mid:raise ValueError('IDENTITY')
        # Existing or interrupted jobs are readback-only. No automatic retransmission.
        if row or mode=='reconcile':
            if readback(job,mid,secret):
                c.execute("INSERT INTO intent VALUES(?,?,?,?) ON CONFLICT(id) DO UPDATE SET state='verified'",(job['id'],mid,'verified',utc()));c.commit()
                return 'sent'
            return 'uncertain'
        with open_smtp() as smtp:
            if smtp.login(QA_RECIPIENT,secret)[0]!=235:raise RuntimeError('AUTH')
            c.execute('INSERT INTO intent VALUES(?,?,?,?)',(job['id'],mid,'sending',utc()));c.commit()
            try:
                if smtp.sendmail(QA_RECIPIENT,[QA_RECIPIENT],raw):raise RuntimeError('REFUSED')
            except Exception:
                c.execute("UPDATE intent SET state='uncertain' WHERE id=?",(job['id'],));c.commit()
                return 'uncertain'
            c.execute("UPDATE intent SET state='smtp_accepted' WHERE id=?",(job['id'],));c.commit()
        for delay in (0,2,4):
            if delay:time.sleep(delay)
            if readback(job,mid,secret):
                c.execute("UPDATE intent SET state='verified' WHERE id=?",(job['id'],));c.commit()
                return 'sent'
        return 'uncertain'
if __name__=='__main__':
    try:
        job=json.load(sys.stdin);mode=sys.argv[1]
        if mode not in ('send','reconcile','preflight'):raise ValueError('MODE')
        if mode=='preflight':build(job);print(json.dumps({'preflight':True}));sys.exit(0)
        state=process(job,mode)
        print(json.dumps({'id':job['id'],'state':state,'receipt':'r25-inbox-'+job['identity'] if state=='sent' else None,'internal_only':True}))
    except Exception as e:
        print(json.dumps({'error_type':type(e).__name__,'state':'uncertain'}));sys.exit(1)
