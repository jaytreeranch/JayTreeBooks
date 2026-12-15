import unittest,sqlite3,tempfile,base64,json,hashlib
from unittest.mock import Mock,patch
from pathlib import Path
from private_adapter import renderer,mailer,transport_api,free_stock,rsa,padding,hashes
from delivery import deliver


class Adapter(unittest.TestCase):
    def test_pinned_api(self):
        session=Mock()
        session.post.return_value.status_code=302
        action=transport_api(session,'a'*64)
        with self.assertRaises(ValueError):
            action('claim',{})
        self.assertFalse(session.post.call_args.kwargs['allow_redirects'])
        with self.assertRaises(ValueError):
            action('other',{})

    def test_fulfillment(self):
        path=tempfile.TemporaryDirectory()
        self.addCleanup(path.cleanup)
        root=Path(path.name)
        rows=[]
        for n in range(1,11):
            key=f'tier-100-{n:03d}'
            b=bytes([n]).hex().encode()
            (root/(key+'.dpapi')).write_bytes(b)
            rows.append(dict(id=key,product='GejHn',uses=1,percent=100,verifiedUnused=True,
                             localJournalSHA256=hashlib.sha256(b).hexdigest()))
        inv=free_stock(rows,root)
        db=sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        k=rsa.generate_private_key(public_exponent=65537,key_size=3072)
        clear=json.dumps({'email':'test@example.invalid','identity':'b'*64}).encode()
        encrypted=k.public_key().encrypt(clear,padding.OAEP(mgf=padding.MGF1(hashes.SHA256()),algorithm=hashes.SHA256(),label=None))
        j=dict(id='reward:'+'b'*64,identity='b'*64,kind='reward',scope='live',product='GejHn',
               sealed=base64.b64encode(encrypted).decode(),state='sending',stock_id=key,tier='audiobook',journal_hash=inv[key]['journal_hash'])
        unprotect=Mock(return_value='QA-ONLY'.encode('utf-16-le'))
        sender='sender@example.invalid'
        bundle=b'test'
        build=renderer(k,inv,root,unprotect,bundle,sender,db)
        connect=Mock()
        connect.return_value.login.return_value=(235,b'')
        connect.return_value.sendmail.return_value={}
        send=mailer(sender,lambda:'test',connect)
        with patch('delivery.STORY',hashlib.sha256(bundle).hexdigest()):
            for _ in range(2):
                self.assertEqual(deliver(db,j,build,send,Mock()),'sent')
            second=dict(j,identity='d'*64,id='reward:'+'d'*64)
            with self.assertRaises(ValueError):
                build(second)
            clear=json.dumps({'email':'another@example.invalid','identity':'d'*64}).encode()
            encrypted=k.public_key().encrypt(clear,padding.OAEP(mgf=padding.MGF1(hashes.SHA256()),algorithm=hashes.SHA256(),label=None))
            second['sealed']=base64.b64encode(encrypted).decode()
            self.assertEqual(deliver(db,second,build,send,Mock()),'uncertain')
            connect.return_value.sendmail.assert_called_once()
            self.assertEqual(connect.return_value.sendmail.call_args.args[1],['test@example.invalid'])
            unprotect.assert_called_once()
            (root/(key+'.dpapi')).write_bytes(b'changed')
            with self.assertRaises(ValueError):
                free_stock(rows,root)

    def test_host_readiness_rejects_mismatched_stock(self):
        from runtime_host import run
        from contextlib import nullcontext
        from types import SimpleNamespace
        import base64
        def enc(n):
            return base64.urlsafe_b64encode(n.to_bytes((n.bit_length()+7)//8,'big')).decode().rstrip('=')
        k=rsa.generate_private_key(public_exponent=65537,key_size=3072)
        numbers=k.public_key().public_numbers()
        host=Mock()
        host.journal=':memory:'
        host.exclusive_lease.side_effect=nullcontext
        host.story.read_bytes.return_value=b'test'
        host.manifest.read_text.return_value='[]'
        host.load_private_key.return_value=k
        host.transport_ready.return_value=True
        rows=[dict(id=str(i),journal_hash=str(i)) for i in range(10)]
        data={'stock':rows,'campaign':'MV-20261213','origin':'https://jaytree-mystery-vault.jaytreebooks.workers.dev',
              'publicKey':json.dumps({'kty':'RSA','n':enc(numbers.n),'e':enc(numbers.e)})}
        api=Mock(return_value=data)
        def check(db,call,build,send,ready,stop,report):
            self.assertTrue(ready())
            data['stock']=rows[:-1]
            with self.assertRaises(ValueError):
                ready()
        with patch('runtime_host.serve',check),patch('runtime_host.transport_api',return_value=api),patch('runtime_host.STORY',hashlib.sha256(b'test').hexdigest()),patch('runtime_host.free_stock',return_value={r['id']:r for r in rows}):
            run(host,Mock(),Mock())
