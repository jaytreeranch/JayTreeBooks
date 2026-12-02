import json,re,unittest,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from build_audiobook_details import build,route
class AudioDetailTests(unittest.TestCase):
    def test_idempotent_and_six_pages(self):
        out=build(ROOT)
        self.assertEqual(len(out),7)
        for p,s in out.items():self.assertEqual(p.read_text(encoding="utf-8"),s)
    def test_current_offer_and_canonical_identity(self):
        catalog=json.loads((ROOT/"data/storefront-catalog.json").read_text(encoding="utf-8"))["books"]
        shelf=(ROOT/"audiobooks.html").read_text(encoding="utf-8")
        graph=json.loads(re.search(r'id="jt-audiobook-catalog">(.*?)</script>',shelf,re.S)[1])["@graph"]
        entities={x["@id"]:x for x in graph if x["@type"]=="Audiobook"}
        for b in catalog:
            path=route(b);s=(ROOT/path).read_text(encoding="utf-8")
            self.assertIn('href="https://jaytreebooks.com/'+path+'"',s)
            self.assertIn('href="'+b["payhip_url"]+'"',s)
            self.assertIn('href="../'+b["sample_page"]+'"',s)
            self.assertIn('href="'+path+'"',shelf)
            self.assertIn("digitally generated",s)
            n=next(x for x in json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>',s,re.S)[1])["@graph"] if x["@type"]=="Audiobook")
            self.assertEqual(n,entities[n["@id"]])
            self.assertNotIn("contentUrl",n)
            self.assertEqual(n["offers"]["price"],b["audiobook_price_usd"])

    def test_maintenance_sitemap_keeps_product_pages(self):
        from seo_content_cleanup import SITEMAP_PATHS
        catalog=json.loads((ROOT/"data/storefront-catalog.json").read_text(encoding="utf-8"))["books"]
        for b in catalog:
            self.assertIn((route(b),route(b)),SITEMAP_PATHS)
