import unittest, sqlite3, time
from unittest.mock import Mock,patch
import delivery as d


class Tests(unittest.TestCase):
    def setUp(self):
        self.j=dict(kind='reward',scope='live',identity='a'*64,id='reward:'+'a'*64,state='sending',journal_hash='d'*64,product='GejHn')
        self.db=sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)

    def test_rewards(self):
        bundle=b'synthetic'
        for tier,pct in d.TIERS.items():
            stock=f'tier-{pct}-001'
            self.j.update(tier=tier,stock_id=stock)
            def make():
                return d.compose(self.j,{'email':'test@example.invalid'},{stock:dict(self.j,id=stock)},lambda *_:'FAKE-ONLY',bundle,'test@example.invalid')
            with self.assertRaises(ValueError):
                make()
            with patch.object(d,'STORY',d.hashlib.sha256(bundle).hexdigest()):
                if pct!=100:
                    with self.assertRaises(ValueError):
                        make()
                    continue
                m=make()
                self.assertEqual(next(m.iter_attachments()).get_payload(decode=True),bundle)
                self.assertIn('FAKE-ONLY',m.get_body().get_content())
                with self.assertRaises(ValueError):
                    self.j['product']='wrong'
                    make()
                self.j['product']='GejHn'

    def test_confirm(self):
        self.j.update(kind='confirmation',id='confirmation:'+'b'*64)
        p=dict(email='test@example.invalid',proof='a'*64,expires=int(time.time())+900)
        def build():
            return d.compose(self.j,p,{},None,None,'test@example.invalid')
        self.assertIn(p['proof'],build().get_content())
        p['expires']=0
        with self.assertRaises(ValueError):
            build()

    def test_unknown(self):
        send=Mock(side_effect=TimeoutError)
        for _ in range(2):
            self.assertEqual(d.deliver(self.db,self.j,Mock(),send,Mock()),'uncertain')
        send.assert_called_once()

    @patch('delivery.time.sleep')
    def test_reconcile(self,_):
        send=Mock(side_effect=[d.DefinitelyNotSubmitted,True])
        with self.assertRaises(TimeoutError):
            d.deliver(self.db,self.j,Mock(),send,Mock(side_effect=TimeoutError))
        self.assertEqual(d.deliver(self.db,self.j,Mock(),send,Mock()),'sent')
        self.assertEqual(send.call_count,2)

    def test_reconcile_before_heartbeat(self):
        api=Mock()
        self.assertEqual(d.cycle(self.db,api,Mock(),Mock(),lambda:False),'transport_offline')
        api.assert_not_called()
        api.return_value={'jobs':[self.j]}
        self.assertEqual(d.cycle(self.db,api,Mock(),Mock(),lambda:True),'review_required')
        self.assertEqual(api.call_count,1)
        self.db.execute("INSERT INTO vault_delivery VALUES(?,'sent')",(self.j['id'],))
        api.reset_mock()
        api.side_effect=[{'jobs':[self.j]},{'state':'sent'},{'ok':True},{'job':None}]
        send=Mock()
        self.assertEqual(d.cycle(self.db,api,Mock(),send,lambda:True),'idle')
        self.assertEqual([c.args[0] for c in api.call_args_list],['reconcile','settle','heartbeat','claim'])
        send.assert_not_called()
