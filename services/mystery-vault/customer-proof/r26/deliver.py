"""Exact-scope internal proof email and story delivery; no public sends."""
import os,sys,json,re,ssl,imaplib,sqlite3,time
from pathlib import Path
from contextlib import closing
from email.message import EmailMessage
from email.parser import BytesParser
from email.policy import SMTP
from cryptography.hazmat.primitives import serialization,hashes
from cryptography.hazmat.primitives.asymmetric import padding
import base64
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'R22_GmailTransport_20261214'))
from gmail_transport import dpapi,HOME,QA_RECIPIENT,open_smtp,qa_message,verify_mime,utc
LOCAL=Path(os.environ['LOCALAPPDATA'])/'JayTree'/'MysteryVault'/'R26Proof'
def token():return dpapi((LOCAL/'token.dpapi').read_bytes(),False).decode('ascii')
def private_key():return serialization.load_der_private_key(dpapi((LOCAL/'rsa.dpapi').read_bytes(),False),None)
def decrypt(c):
    return json.loads(private_key().decrypt(base64.b64decode(c,validate=True),padding.OAEP(mgf=padding.MGF1(hashes.SHA256()),algorithm=hashes.SHA256(),label=None)))
def build(j):
    kind=j['kind'];ident=j['identity']
    if kind not in ('confirmation','reward') or not re.fullmatch('[0-9a-f]{64}',ident) or j['state']!='sending':raise ValueError('JOB')
    if not re.fullmatch(kind+r':[0-9a-f]{64}',j['id']):raise ValueError('JOB_ID')
    data=decrypt(j['sealed'])
    if data.get('email')!=QA_RECIPIENT:raise ValueError('RECIPIENT')
    mid='<vault-r26-'+j['id'].replace(':','-')+'@jaytreebooks.com>'
    if kind=='confirmation':
        if set(data)!= {'email','proof','expires'} or not re.fullmatch('[0-9a-f]{64}',data['proof']):raise ValueError('PROOF')
        m=EmailMessage(policy=SMTP);m['From']='JayTree Books <'+QA_RECIPIENT+'>';m['To']=QA_RECIPIENT
        m['Subject']='[INTERNAL QA ONLY] Verify your Mystery Vault entry'
        m['Message-ID']=mid
        m.set_content('Private confirmation acceptance. This is not a public prize entry.\n\nVerification token: '+data['proof']+'\nExpires in ten minutes. Do not forward.\n')
    else:
        if set(data)!= {'email'} or j['id']!='reward:'+ident:raise ValueError('REWARD')
        m=BytesParser(policy=SMTP).parsebytes(qa_message('story',run='R26-proof'))
        m.replace_header('Message-ID',mid)
    return m.as_bytes(),mid,data
def inbox(j,mid,secret,data):
    with imaplib.IMAP4_SSL('imap.gmail.com',993,ssl_context=ssl.create_default_context(),timeout=15) as c:
        c.login(QA_RECIPIENT,secret)
        if c.select('INBOX',readonly=True)[0]!='OK':raise RuntimeError('INBOX')
        status,result=c.uid('search',None,'HEADER','Message-ID','"'+mid+'"')
        if status!='OK':raise RuntimeError('SEARCH')
        ids=result[0].split()
        if not ids:return None
        if len(ids)!=1:raise ValueError('DUPLICATE')
        status,result=c.uid('fetch',ids[0],'(BODY.PEEK[])')
        if status!='OK':raise RuntimeError('FETCH')
        raw=next(x[1] for x in result if isinstance(x,tuple))
        m=BytesParser(policy=SMTP).parsebytes(raw)
        if str(m['To'])!=QA_RECIPIENT:raise ValueError('RECIPIENT')
        if j['kind']=='reward':
            verify_mime(raw,'story');return {'inbox_verified':True,'hashes_verified':True}
        body=m.get_body(preferencelist=('plain',)).get_content()
        proof=re.search(r'Verification token: ([0-9a-f]{64})',body)
        if not proof or proof.group(1)!=data['proof']:raise ValueError('PROOF_READBACK')
        return {'inbox_verified':True,'proof':proof.group(1)}
def deliver(j,mode):
    raw,mid,data=build(j)
    secret=dpapi((HOME/'gmail-app-password.dpapi').read_bytes(),False).decode('ascii')
    with closing(sqlite3.connect(LOCAL/'intent.sqlite',timeout=10)) as c:
        c.execute('CREATE TABLE IF NOT EXISTS intent (id TEXT PRIMARY KEY,mid TEXT NOT NULL,state TEXT NOT NULL,utc TEXT NOT NULL)');c.commit()
        row=c.execute('SELECT state,mid FROM intent WHERE id=?',(j['id'],)).fetchone()
        if row and row[1]!=mid:raise ValueError('IDENTITY')
        if row or mode=='reconcile':
            result=inbox(j,mid,secret,data)
        else:
            if j['kind']=='confirmation' and data['expires']<=time.time():raise ValueError('EXPIRED')
            with open_smtp() as smtp:
                if smtp.login(QA_RECIPIENT,secret)[0]!=235:raise RuntimeError('AUTH')
                c.execute('INSERT INTO intent VALUES(?,?,?,?)',(j['id'],mid,'sending',utc()));c.commit()
                try:
                    if smtp.sendmail(QA_RECIPIENT,[QA_RECIPIENT],raw):raise RuntimeError('REFUSED')
                except Exception:
                    c.execute("UPDATE intent SET state='uncertain' WHERE id=?",(j['id'],));c.commit()
                    return {'state':'uncertain'}
                c.execute("UPDATE intent SET state='smtp_accepted' WHERE id=?",(j['id'],));c.commit()
            result=None
            for delay in (0,2,4):
                if delay:time.sleep(delay)
                result=inbox(j,mid,secret,data)
                if result:break
        if not result:return {'state':'uncertain'}
        c.execute("INSERT INTO intent VALUES(?,?,?,?) ON CONFLICT(id) DO UPDATE SET state='verified'",(j['id'],mid,'verified',utc()));c.commit()
        return {'state':'sent','receipt':'r26-inbox-'+j['id'],**result}
if __name__=='__main__':
    try:
        if sys.argv[1:]==['token-local']:print(token())
        elif sys.argv[1:] in (['send'],['reconcile']):
            print(json.dumps(deliver(json.load(sys.stdin),sys.argv[1])))
        else:raise ValueError('MODE')
    except Exception as e:
        print(json.dumps({'error_type':type(e).__name__,'state':'uncertain'}));sys.exit(1)
