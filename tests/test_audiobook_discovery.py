import json
import re
import unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

class AudiobookDiscoveryTests(unittest.TestCase):
    def test_catalog_entities_match_visible_current_offers(self):
        text = (ROOT / "audiobooks.html").read_text(encoding="utf-8")
        blocks = re.findall(r'id="jt-audiobook-catalog">(.*?)</script>', text, re.S)
        self.assertEqual(len(blocks), 1)
        graph = json.loads(blocks[0])["@graph"]
        items = {n["@id"].split("#")[-1]: n for n in graph if n["@type"] == "Audiobook"}
        catalog = json.loads((ROOT / "data/storefront-catalog.json").read_text(encoding="utf-8"))["books"]
        live = [b for b in catalog if b["audiobook_status"] == "available"]
        self.assertEqual(set(items), {b["slug"] for b in live})
        for b in live:
            n = items[b["slug"]]
            self.assertEqual(n["offers"]["url"], b["payhip_url"])
            self.assertEqual(n["offers"]["price"], str(b["audiobook_price_usd"]))
            self.assertIn("Vivian Arlow", n["description"])
            self.assertIn("digitally generated", n["description"])
            self.assertTrue((ROOT / b["sample_page"]).is_file())
            self.assertTrue((ROOT / b["book_page"]).is_file())
            self.assertIn('id="' + b["slug"] + '"', text)
            self.assertNotIn("contentUrl", n)
    def test_author_identity(self):
        profile = "https://www.goodreads.com/author/show/60200835.JayTree_Books"
        for name in ["index.html", "about.html", "home-v2.html"]:
            self.assertIn(profile, (ROOT / name).read_text(encoding="utf-8"))
