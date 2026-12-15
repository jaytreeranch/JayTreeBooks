"""Private delivery core. Transport, protected custody and worker API are injected."""
import hashlib
import re
import sqlite3
import time
from email.message import EmailMessage
from email.policy import SMTP

STORY = 'eb956562cd2347b2112077582a1bdaf3c0b07c32f1733913fad21e9a5db31e9f'
TIERS = {'ten':10,'fifteen':15,'twenty':20,'twentyfive':25,'audiobook':100}


def require(condition):
    if not condition:
        raise ValueError('invalid delivery scope')


def compose(job, payload, inventory, resolve, bundle, sender):
    kind = job['kind']
    require(kind in ('confirmation','reward') and job['state']=='sending' and job['scope']=='live')
    require(re.fullmatch(kind+':[0-9a-f]{64}',job['id']) and re.fullmatch('[0-9a-f]{64}',job['identity']))
    address = payload['email']
    require(re.fullmatch(r"[a-z0-9.!#$%&'*+/=?^_`{|}~-]{1,64}@[a-z0-9-]+(?:\.[a-z0-9-]+)+",address))
    m = EmailMessage(policy=SMTP)
    m['From'] = 'JayTree Books <'+sender+'>'
    m['To'] = address
    m['Message-ID'] = '<vault-'+job['id'].replace(':','-')+'@jaytreebooks.com>'
    if kind=='confirmation':
        require(set(payload)=={'email','proof','expires'} and re.fullmatch('[0-9a-f]{64}',payload['proof']))
        require(time.time()+15 < payload['expires'] <= time.time()+930)
        m['Subject']='Your JayTree Mystery Vault verification code'
        m.set_content('Paste this code into the Vault tab where you requested it. It expires 15 minutes after your request.\n\n'
                      +payload['proof']+'\n\nIf you did not request this code, ignore this email.')
    else:
        require(job['id']=='reward:'+job['identity'] and set(payload)=={'email'})
        require(hashlib.sha256(bundle).hexdigest()==STORY)
        require(job['tier']=='audiobook')
        pct=100
        stock=job['stock_id']
        require(re.fullmatch(f'tier-{pct}-0(?:0[1-9]|10)',stock))
        row=inventory[stock]
        require(row['id']==stock and row['tier']==job['tier'] and row['scope']=='live')
        require(row['product']==job['product']=='GejHn')
        require(re.fullmatch('[a-f0-9]{64}',row['journal_hash']) and row['journal_hash']==job['journal_hash'])
        code=resolve(stock,row['journal_hash'])
        attach_free_reward(m,code,bundle)
    return m


def attach_free_reward(m, code, bundle):
    """Shared MIME rendering for the private one-use prize and inbox acceptance."""
    require(hashlib.sha256(bundle).hexdigest()==STORY)
    require(re.fullmatch('[A-Za-z0-9_-]{3,80}',code))
    m['Subject']='Your Mystery Vault reward and The Last Checkout'
    m.set_content('You won a free copy of the Second Draft audiobook, narrated by Vivian Arlow.\n\n'
                  'Visit https://payhip.com/b/GejHn and enter your single-use coupon at checkout.\n\n'
                  +code+'\n\nThis private code works once. Do not share it. Check that your total is zero before ordering. The attached ZIP contains The Last Checkout in PDF and EPUB.')
    m.add_attachment(bundle,maintype='application',subtype='zip',filename='The-Last-Checkout.zip')
    return m


class DefinitelyNotSubmitted(Exception):
    """Only for proven failures before any provider submission."""


def deliver(db, job, build, send, settle):
    # The local journal holds no message bodies, coupons or email addresses.
    key=job['id']
    require(re.fullmatch('(reward|confirmation):[0-9a-f]{64}',key))
    db.execute('CREATE TABLE IF NOT EXISTS vault_delivery (id TEXT PRIMARY KEY,state TEXT NOT NULL)')
    with db:
        first=db.execute("INSERT OR IGNORE INTO vault_delivery VALUES(?,'preparing')",(key,)).rowcount
        state=db.execute('SELECT state FROM vault_delivery WHERE id=?',(key,)).fetchone()[0]
    if not first:
        if state in ('sent','uncertain'):
            settle(key,state)
        return state
    state='uncertain'
    try:
        message=build(job)
        with db:
            db.execute("UPDATE vault_delivery SET state='sending' WHERE id=?",(key,))
        for attempt in range(3):
            try:
                if send(message) is True:
                    state='sent'
                break
            except DefinitelyNotSubmitted:
                if attempt<2:
                    time.sleep(2**attempt)
    except Exception:
        # Never retry an ambiguous SMTP outcome.
        state='uncertain'
    with db:
        db.execute('UPDATE vault_delivery SET state=? WHERE id=?',(state,key))
    settle(key,state)
    return state

def cycle(db, api, build, send, ready):
    """Single dispatcher cycle. API receives a route and a JSON object."""
    if not ready():
        return 'transport_offline'

    def settle(key, state):
        payload = {'id':key,'state':state}
        if state == 'sent':
            payload['receipt'] = 'r27-provider-'+key
        require(api('settle',payload)['state']==state)

    db.execute('CREATE TABLE IF NOT EXISTS vault_delivery (id TEXT PRIMARY KEY,state TEXT NOT NULL)')
    for job in api('reconcile',{})['jobs']:
        prior=db.execute('SELECT state FROM vault_delivery WHERE id=?',(job['id'],)).fetchone()
        if not prior or prior[0]!='sent':
            # Unknown provider result must be reconciled before admitting more customers.
            return 'review_required'
        settle(job['id'],'sent')
    if db.execute("SELECT count(*) FROM vault_delivery WHERE state!='sent'").fetchone()[0]:
        return 'review_required'
    require(api('heartbeat',{})['ok'] is True)
    job=api('claim',{})['job']
    if not job:
        return 'idle'
    return deliver(db,job,build,send,settle)


def serve(db, api, build, send, ready, stop, report):
    """Caller owns the process lifetime. No timers/tasks registered with Windows."""
    while not stop.is_set():
        try:
            state=cycle(db,api,build,send,ready)
        except Exception:
            state='connection_or_receipt_failure'
        report(state)
        if state in ('review_required','uncertain'):
            return
        stop.wait(1 if state=='sent' else 10)
