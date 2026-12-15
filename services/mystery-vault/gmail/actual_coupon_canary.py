"""Internal actual-coupon mail acceptance only. Never issues or redeems a coupon.

Reads only the five preverified local stock journals. Sends only to the
JayTree business mailbox; never accepts an address from an external caller.
"""
from pathlib import Path
import sys, os, json, re, sqlite3, hashlib, ssl, imaplib
from contextlib import closing
from email.parser import BytesParser
from email.policy import SMTP
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'R22_GmailTransport_20261214'))
from gmail_transport import HOME,dpapi,open_smtp,utc,verify_mime,QA_RECIPIENT,qa_message,TIERS
STOCK=Path(os.environ['LOCALAPPDATA'])/'JayTree'/'MysteryVault'
TIERS_LIVE=('ten','fifteen','twenty','twentyfive','audiobook')
RUN='R24-20261214'
def check_receipt():
    r=json.loads((ROOT.parent/'R23_Inventory_20261214'/'INVENTORY_RECEIPT.json').read_text(encoding='utf-8-sig'))
    if (r.get('product')!='GejHn' or r.get('unused')!=[10,15,20,25,100] or
        r.get('new100InventoryId')!='audiobook-001' or r.get('new100SellerReadback') is not True or
        r.get('orderSubmitted') is not False or r.get('liveInventoryLoaded') is not False):
        raise ValueError('INVENTORY_RECEIPT')
def stock_code(tier):
    if tier not in TIERS_LIVE:raise ValueError('TIER')
    check_receipt()
    f=(STOCK/'R23Inventory'/'audiobook-001.dpapi' if tier=='audiobook' else STOCK/'R12BrowserCanary'/f'{TIERS[tier]}.dpapi')
    text=f.read_text(encoding='utf-8-sig').strip()
    if not re.fullmatch('[0-9a-fA-F]+',text):raise ValueError('JOURNAL_FORMAT')
    code=dpapi(bytes.fromhex(text),False).decode('utf-16-le')
    if not re.fullmatch(r'JTV(?:QA)?[A-F0-9]{16,20}',code):raise ValueError('CODE_FORMAT')
    return code
def message(tier):
    actual=stock_code(tier);fixture='TEST-NOT-REDEEMABLE-'+tier.upper()
    raw=qa_message(tier,run=RUN,product='GejHn',code=fixture)
    m=BytesParser(policy=SMTP).parsebytes(raw)
    part=m.get_body(preferencelist=('plain',))
    body=part.get_content()
    # Preserve exact attachments and QA recipient, remove fixture-only instructions.
    body=body.replace('Simulated bonus:', 'Reserved internal test bonus:').replace('NONREDEEMABLE TEST CODE: '+fixture,'PRIVATE REDEEMABLE TEST CODE: '+actual)
    body=body.replace('Do not enter this code or place an order. A live message must carry a separately verified single-use, product-specific code and actual terms.','This actual code is reserved for internal acceptance only. Do not forward, publish, redeem, or place an order.')
    if actual not in body or fixture in body:raise ValueError('BODY')
    part.set_content(body)
    raw=m.as_bytes();verify_mime(raw,tier)
    return raw,actual
def send(tier):
    raw,code=message(tier)
    mid=str(BytesParser(policy=SMTP).parsebytes(raw)['Message-ID'])
    secret=dpapi((HOME/'gmail-app-password.dpapi').read_bytes(),False).decode('ascii')
    with closing(sqlite3.connect(HOME/'actual-coupon-qa.sqlite',timeout=10)) as conn:
        conn.execute('CREATE TABLE IF NOT EXISTS intent (message_id TEXT PRIMARY KEY,tier TEXT NOT NULL,state TEXT NOT NULL,utc TEXT NOT NULL)')
        conn.commit()
        with open_smtp() as smtp:
            if smtp.login(QA_RECIPIENT,secret)[0]!=235:raise RuntimeError('AUTH')
            try:
                conn.execute('INSERT INTO intent VALUES(?,?,?,?)',(mid,tier,'sending',utc()));conn.commit()
            except sqlite3.IntegrityError:raise RuntimeError('INTENT_EXISTS_RECONCILE') from None
            try:
                if smtp.sendmail(QA_RECIPIENT,[QA_RECIPIENT],raw):raise RuntimeError('REFUSED')
            except Exception:
                conn.execute("UPDATE intent SET state='uncertain' WHERE message_id=?",(mid,));conn.commit()
                raise RuntimeError('UNCERTAIN_DO_NOT_RESEND') from None
            conn.execute("UPDATE intent SET state='smtp_accepted' WHERE message_id=?",(mid,));conn.commit()
    return {'tier':tier,'accepted':True,'internal_only':True,'redeemed':False}
def verify():
    result=[]
    with imaplib.IMAP4_SSL('imap.gmail.com',993,ssl_context=ssl.create_default_context(),timeout=20) as imap:
        imap.login(QA_RECIPIENT,dpapi((HOME/'gmail-app-password.dpapi').read_bytes(),False).decode('ascii'))
        if imap.select('INBOX',readonly=True)[0]!='OK':raise RuntimeError('INBOX')
        for tier in TIERS_LIVE:
            mid='<vault-qa-'+RUN+'-'+tier+'@jaytreebooks.com>'
            typ,data=imap.uid('search',None,'HEADER','Message-ID','"'+mid+'"')
            if typ!='OK' or len(data[0].split())!=1:raise RuntimeError('COUNT_'+tier)
            typ,data=imap.uid('fetch',data[0].split()[0],'(BODY.PEEK[])')
            if typ!='OK':raise RuntimeError('FETCH_'+tier)
            raw=next(x[1] for x in data if isinstance(x,tuple))
            verify_mime(raw,tier)
            body=BytesParser(policy=SMTP).parsebytes(raw).get_body(preferencelist=('plain',)).get_content()
            code=stock_code(tier)
            if 'PRIVATE REDEEMABLE TEST CODE: '+code not in body or 'https://payhip.com/b/GejHn' not in body:raise RuntimeError('COUPON_MISMATCH')
            result.append({'tier':tier,'inbox':True,'actual_code_match':True,'product_link_match':True,'attachment_hash_match':True,'redeemed':False})
    return result
if __name__=='__main__':
    try:
        if sys.argv[1:]==['preflight']:
            for t in TIERS_LIVE:message(t)
            print(json.dumps({'preflight':True,'tiers':len(TIERS_LIVE),'mail_sent':False}))
        elif sys.argv[1:]==['verify']:print(json.dumps(verify()))
        elif len(sys.argv)==3 and sys.argv[1]=='send':print(json.dumps(send(sys.argv[2])))
        else:raise ValueError('INVOCATION')
    except Exception as e:
        # Never expose actual codes or provider responses.
        print(json.dumps({'ok':False,'error_type':type(e).__name__}));raise SystemExit(1)

