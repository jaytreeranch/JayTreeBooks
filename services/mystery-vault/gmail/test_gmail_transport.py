import unittest,tempfile,sqlite3
from contextlib import closing
from pathlib import Path
from gmail_transport import *
class MockSMTP:
    def __init__(self,fail=False):self.fail=fail;self.messages=[]
    def __enter__(self):return self
    def __exit__(self,*a):pass
    def login(self,user,pw):assert user==QA_RECIPIENT and pw=='abcdefghijklmnop';return (235,b'OK')
    def sendmail(self,from_,to,raw):
        assert from_==QA_RECIPIENT and to==[QA_RECIPIENT]
        if self.fail:raise TimeoutError()
        self.messages.append(raw);return {}
class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.home=Path(self.tmp.name);self.smtp=MockSMTP()
        enroll('abcd efgh ijkl mnop',home=self.home,connector=lambda:self.smtp,protect=lambda b:b'ENC'+b)
    def send(self,t,run='qa1',fail=False):return send_qa(t,run,home=self.home,connector=lambda:MockSMTP(True) if fail else self.smtp,unprotect=lambda b:b[3:])
    def test_all_seven(self):
        for t in TIERS:self.assertTrue(self.send(t)['smtp_accepted'])
        self.assertEqual(len(self.smtp.messages),7)
        for t,raw in zip(TIERS,self.smtp.messages):verify_mime(raw,t)
    def test_duplicate(self):
        self.send('story')
        with self.assertRaisesRegex(RuntimeError,'EXISTING_SEND_INTENT'):self.send('story')
        self.assertEqual(len(self.smtp.messages),1)
    def test_uncertain(self):
        with self.assertRaisesRegex(RuntimeError,'SMTP_UNCERTAIN'):self.send('dossier',fail=True)
        with self.assertRaisesRegex(RuntimeError,'EXISTING_SEND_INTENT'):self.send('dossier')
        with closing(sqlite3.connect(self.home/'internal-qa-mail.sqlite')) as c:self.assertEqual(c.execute('select state from send_intent').fetchone()[0],'uncertain')
    def test_existing_credential(self):
        with self.assertRaisesRegex(RuntimeError,'EXISTING_CREDENTIAL'):enroll('abcdefghijklmnop',home=self.home,connector=lambda:self.smtp,protect=lambda b:b)
    def test_invalid_password(self):
        with self.assertRaisesRegex(ValueError,'APP_PASSWORD_FORMAT'):enroll('normal password',home=self.home)
    def test_no_live_tier(self):
        with self.assertRaisesRegex(ValueError,'QA_JOB'):self.send('invalid')
if __name__=='__main__':unittest.main(verbosity=2)
