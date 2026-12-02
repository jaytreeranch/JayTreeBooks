import io
import unittest
import urllib.error
from pathlib import Path
from scripts.submit_indexnow import prepare, submit, ROOT, KEY_URL, ENDPOINT

class Response(io.BytesIO):
    def __init__(self, url, body=b"", status=200):
        super().__init__(body)
        self.url, self.status = url, status
    def geturl(self):
        return self.url

class IndexNowTests(unittest.TestCase):
    def setUp(self):
        self.url = "https://jaytreebooks.com/audiobooks.html"
        self.payload = prepare(ROOT,[self.url,self.url])
    def test_deduplication(self):
        self.assertEqual(self.payload["urlList"],[self.url])
    def test_reject_other_hosts(self):
        for url in ("https://example.com/","https://www.jaytreebooks.com/audiobooks.html",self.url+"?x=1",self.url+"#sample","https://jaytreebooks.com/not-a-page"):
            with self.assertRaises(ValueError):prepare(ROOT,[url])
    def test_acceptance(self):
        calls=[]
        def fake(req,timeout):
            url=req if isinstance(req,str) else req.full_url
            calls.append(url)
            return Response(url,self.payload["key"].encode() if url==KEY_URL else b"")
        self.assertEqual(submit(self.payload,fake)["status"],"accepted")
        self.assertEqual(calls,[KEY_URL,self.url,ENDPOINT])
    def test_invalid_key_blocks_submission(self):
        with self.assertRaises(ValueError):submit(self.payload,lambda req,timeout:Response(KEY_URL,b"wrong"))
    def test_pending_not_indexed(self):
        def fake(req,timeout):
            url=req if isinstance(req,str) else req.full_url
            return Response(url,self.payload["key"].encode() if url==KEY_URL else b"",202 if url==ENDPOINT else 200)
        self.assertEqual(submit(self.payload,fake)["status"],"pending_key_validation")
    def test_redirect_blocks_submission(self):
        def fake(req,timeout):
            url=req if isinstance(req,str) else req.full_url
            return Response(url if url==KEY_URL else "https://example.com/",self.payload["key"].encode())
        with self.assertRaises(ValueError):submit(self.payload,fake)

class KindleUnlimitedDiscoveryTests(unittest.TestCase):
    def test_six_current_editions(self):
        import json
        import re
        catalog = json.loads((ROOT / "data/storefront-catalog.json").read_text(encoding="utf-8"))["books"]
        self.assertEqual(len(catalog),6)
        self.assertTrue(all(b["kindle_unlimited"] for b in catalog))
        page = (ROOT / "kindle-unlimited-mystery-books.html").read_text(encoding="utf-8")
        self.assertEqual(page.count('class="discovery-card"'),6)
        self.assertIn("B0HD2H8586", page)
        nodes = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>',page,re.S)[1])["@graph"]
        items = next(n for n in nodes if n["@type"]=="ItemList")
        self.assertEqual(items["numberOfItems"],6)
        self.assertEqual(len(items["itemListElement"]),6)
