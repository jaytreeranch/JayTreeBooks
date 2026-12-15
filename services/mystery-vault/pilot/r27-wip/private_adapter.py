"""Private adapter functions. No credentials, provisioning or automatic startup."""
import base64
import hashlib
import json
import re
import smtplib
import ssl
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from delivery import compose, require, DefinitelyNotSubmitted


def transport_api(session, token):
    """Fixed service origin. Never send bearer credentials to a redirect."""
    require(re.fullmatch('[a-f0-9]{64}',token))
    def call(action,payload):
        require(action in {'claim','settle','reconcile','heartbeat','readiness'})
        r=session.post('https://jaytree-mystery-vault.jaytreebooks.workers.dev/pilot-worker/'+action,
                       headers={'Authorization':'Bearer '+token,'Accept':'application/json'},
                       json=payload,allow_redirects=False,timeout=(4,12))
        require(r.status_code==200 and r.headers.get('Content-Type','').split(';')[0]=='application/json')
        body=r.json()
        require(type(body) is dict)
        return body
    return call


def free_stock(rows, root):
    stock={}
    for row in rows:
        if row['percent']!=100:
            continue
        key=row['id']
        require(re.fullmatch('tier-100-0(?:0[1-9]|10)',key) and key not in stock)
        require(row['product']=='GejHn' and row['verifiedUnused'] is True and row['uses']==1)
        path=root/(key+'.dpapi')
        require(path.resolve().parent==root.resolve() and not path.is_symlink())
        digest=hashlib.sha256(path.read_bytes()).hexdigest()
        require(digest==row['localJournalSHA256'].lower())
        stock[key]=dict(id=key,scope='live',product='GejHn',tier='audiobook',journal_hash=digest)
    require(len(stock)==10 and len({s['journal_hash'] for s in stock.values()})==10)
    return stock


def renderer(private_key, inventory, root, unprotect, bundle, sender, db):
    require(isinstance(private_key,rsa.RSAPrivateKey) and private_key.key_size>=3072)
    db.execute('CREATE TABLE IF NOT EXISTS vault_free_reservation (job TEXT PRIMARY KEY, stock TEXT UNIQUE, identity TEXT UNIQUE)')
    def build(job):
        require(job['scope']=='live' and job['state']=='sending')
        raw=private_key.decrypt(base64.b64decode(job['sealed'],validate=True),
             padding.OAEP(mgf=padding.MGF1(hashes.SHA256()),algorithm=hashes.SHA256(),label=None))
        payload=json.loads(raw)
        require(type(payload) is dict)
        if job['kind']=='reward':
            require(payload.pop('identity',None)==job['identity'])
        def resolve(key,digest):
            require(inventory[key]['journal_hash']==digest)
            path=root/(key+'.dpapi')
            require(path.resolve().parent==root.resolve() and not path.is_symlink())
            contents=path.read_bytes()
            require(hashlib.sha256(contents).hexdigest()==digest)
            with db:
                db.execute('INSERT INTO vault_free_reservation VALUES (?,?,?)',(job['id'],key,job['identity']))
            return unprotect(bytes.fromhex(contents.decode('utf-8-sig').strip())).decode('utf-16-le')
        return compose(job,payload,inventory,resolve,bundle,sender)
    return build


def mailer(sender, password, connect=smtplib.SMTP_SSL):
    """Return success only for an accepted, single-recipient submission."""
    def send(message):
        addresses=message['To'].addresses
        require(len(addresses)==1 and not message.get('Bcc') and not message.get('Cc'))
        require(message['From'].addresses[0].addr_spec==sender)
        wire=message.as_bytes()
        try:
            smtp=connect('smtp.gmail.com',465,timeout=15,context=ssl.create_default_context())
        except (TimeoutError,ConnectionError):
            raise DefinitelyNotSubmitted() from None
        try:
            require(smtp.login(sender,password())[0]==235)
            return smtp.sendmail(sender,[addresses[0].addr_spec],wire)=={}
        finally:
            smtp.close()
    return send
