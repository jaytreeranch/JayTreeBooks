"""R40 isolated business mailbox check. No customer addresses or live stock."""
import sys, ssl, imaplib, hashlib, sqlite3, json
from pathlib import Path
from email.message import EmailMessage
from email.policy import SMTP
from email.parser import BytesParser
from contextlib import closing
import delivery as d


def run(root, mode):
    sys.path.insert(0,str(root/'R24_LiveMailAcceptance_20261214'))
    import actual_coupon_canary as qa
    code=qa.stock_code('audiobook')
    bundle=(root/'R13_ReaderDelivery_20261213'/'The_Last_Checkout_Complete_Reader_Bundle.zip').read_bytes()
    addr=qa.QA_RECIPIENT
    d.require(addr=='jaytreebooks@gmail.com')
    ident=hashlib.sha256(b'JayTree-vault-R40-private-QA-only').hexdigest()
    job={'id':'reward:'+ident}
    mid='<vault-qa-R40-'+ident[:12]+'@jaytreebooks.com>'
    def build(_):
        m=EmailMessage(policy=SMTP)
        m['From']=m['To']=addr
        m['Message-ID']=mid
        d.attach_free_reward(m,code,bundle)
        m.replace_header('Subject','[Internal QA only - do not redeem] '+str(m['Subject']))
        return m
    def check(raw):
        m=BytesParser(policy=SMTP).parsebytes(raw)
        body=m.get_body(preferencelist=('plain',)).get_content()
        d.require(str(m['Message-ID'])==mid and str(m['To'])==addr)
        d.require(body.count(code)==1 and 'https://payhip.com/b/GejHn' in body and 'works once' in body)
        parts=list(m.iter_attachments())
        d.require(len(parts)==1 and parts[0].get_payload(decode=True)==bundle)
    check(build(job).as_bytes())
    if mode=='check':
        return {'mime':'pass'}
    def password():
        return qa.dpapi((qa.HOME/'gmail-app-password.dpapi').read_bytes(),False).decode('ascii')
    if mode=='verify':
        with imaplib.IMAP4_SSL('imap.gmail.com',993,ssl_context=ssl.create_default_context(),timeout=12) as box:
            box.login(addr,password())
            d.require(box.select('INBOX',readonly=True)[0]=='OK')
            status,rows=box.uid('search',None,'HEADER','Message-ID','"'+mid+'"')
            d.require(status=='OK' and len(rows[0].split())==1)
            status,records=box.uid('fetch',rows[0].split()[0],'(BODY.PEEK[])')
            d.require(status=='OK')
            check(next(x[1] for x in records if isinstance(x,tuple)))
            return {'inbox_matches':1,'exact_qa_coupon':True,'story_sha256':d.STORY,'customer_sends':0}
    d.require(mode in ('send','replay'))
    calls=[]
    def send(m):
        d.require(mode=='send' and not calls)
        check(m.as_bytes())
        calls.append(1)
        with qa.open_smtp() as smtp:
            d.require(smtp.login(addr,password())[0]==235)
            d.require(not smtp.sendmail(addr,[addr],m.as_bytes()))
        return True
    with closing(sqlite3.connect(qa.HOME/'r40-mail-only.sqlite')) as db:
        if mode=='replay':
            d.require(db.execute('SELECT state FROM vault_delivery WHERE id=?',(job['id'],)).fetchone()==('sent',))
        state=d.deliver(db,job,build,send,lambda key,s:d.require(key==job['id'] and s=='sent'))
        return {'state':state,'smtp_calls':len(calls),'internal_only':True}


if __name__=='__main__':
    try:
        print(json.dumps(run(Path(sys.argv[1]),sys.argv[2])))
    except Exception as exc:
        print(json.dumps({'blocked':type(exc).__name__}))
        raise SystemExit(1)
