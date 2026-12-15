"""Host integration. The authorized host supplies custody, stop signal and monitoring."""
import hashlib
import json
import sqlite3
from contextlib import closing
import requests
from private_adapter import free_stock, mailer, renderer, transport_api
from delivery import require, serve, STORY


def run(custody, stop, report):
    """Serve a single approved campaign. Refuse mismatched or incomplete inventory."""
    with custody.exclusive_lease(), closing(sqlite3.connect(custody.journal,timeout=5)) as db, requests.Session() as session:
        db.execute('PRAGMA synchronous=FULL')
        require(db.execute('PRAGMA quick_check').fetchall()==[('ok',)])
        session.trust_env=False
        bundle=custody.story.read_bytes()
        require(hashlib.sha256(bundle).hexdigest()==STORY)
        rows=json.loads(custody.manifest.read_text(encoding='utf-8-sig'))
        inventory=free_stock(rows,custody.stock_root)
        key=custody.load_private_key()
        build=renderer(key,inventory,custody.stock_root,custody.unprotect,bundle,custody.sender,db)
        send=mailer(custody.sender,custody.password)
        api=transport_api(session,custody.dispatch_token())
        def ready():
            if not custody.transport_ready():
                return False
            check=api('readiness',{})
            require(check['campaign']=='MV-20261213')
            require(check['origin']=='https://jaytree-mystery-vault.jaytreebooks.workers.dev')
            jwk=json.loads(check['publicKey'])
            import base64
            def number(field):
                return int.from_bytes(base64.urlsafe_b64decode(jwk[field]+'==='),'big')
            numbers=key.public_key().public_numbers()
            require(jwk['kty']=='RSA' and number('n')==numbers.n and number('e')==numbers.e)
            expected={item['id']:item['journal_hash'] for item in inventory.values()}
            actual={item['id']:item['journal_hash'] for item in check['stock']}
            require(len(check['stock'])==10 and actual==expected)
            return True
        serve(db,api,build,send,ready,stop,report)
