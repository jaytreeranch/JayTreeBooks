from pathlib import Path
import unittest
from html.parser import HTMLParser

ROOT = Path(__file__).resolve().parents[1]
URL = "merch.html"

class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.links.append(dict(attrs))

class MerchandiseOfferTests(unittest.TestCase):
    def test_verified_collection_link(self):
        html = (ROOT / "home-v2.html").read_text(encoding="utf-8")
        parser = Links()
        parser.feed(html)
        matches = [x for x in parser.links if x.get("href") == URL and x.get("data-placement") == "home_merchandise"]
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0].get("data-placement"), "home_merchandise")
        self.assertEqual(html.count('id="merchandise"'), 1)
        self.assertIn("Browse prices", html)
        self.assertIn('href="https://shop.jaytreebooks.com/b/8zbFB"', html)

    def test_catalog_and_navigation(self):
        import json
        catalog = json.loads((ROOT / "data/merch-catalog.json").read_text(encoding="utf-8"))
        page = (ROOT / "merch.html").read_text(encoding="utf-8")
        self.assertEqual(catalog["store"], "https://merch.jaytreebooks.com")
        self.assertNotIn("https://jaytree-marketplace-shop.fourthwall.com", page)
        self.assertIn(catalog["store"] + "/collections/apparel-gifts", page)
        self.assertGreater(len(catalog["products"]), 0)
        self.assertEqual(page.count('class="merch-card"'), len(catalog["products"]))
        for row in catalog["products"]:
            self.assertIn(catalog["store"] + "/products/" + row["slug"], page)
        for name in ("home-v2.html", "books.html", "audiobooks.html", "samples.html"):
            source = (ROOT / name).read_text(encoding="utf-8")
            self.assertGreaterEqual(source.count('href="merch.html"'), 2)

    def test_merch_generator_and_invalid_input(self):
        import sys, json, copy
        sys.path.insert(0, str(ROOT / "scripts"))
        import build_merch_catalog as gen
        data=json.loads((ROOT/"data/merch-catalog.json").read_text(encoding="utf-8"))
        page=(ROOT/"merch.html").read_text(encoding="utf-8")
        self.assertEqual(gen.build(page,data),page)
        changed=copy.deepcopy(data); changed["products"][0]["price"]="$20.99"
        self.assertIn("$20.99",gen.build(page,changed))
        changed=copy.deepcopy(data); changed["products"].append(changed["products"][0])
        with self.assertRaises(AssertionError):gen.build(page,changed)
        changed=copy.deepcopy(data); changed["products"][0]["image"]="https://example.com/image.png"
        with self.assertRaises(AssertionError):gen.build(page,changed)
        changed=copy.deepcopy(data); changed["products"]=[]
        with self.assertRaises(AssertionError):gen.build(page,changed)

    def test_independent_marketplace_outside_dynamic_catalog(self):
        page=(ROOT/"merch.html").read_text(encoding="utf-8")
        after=page.split("<!-- MERCH_CATALOG_END -->",1)[1]
        parser=Links(); parser.feed(after)
        url="https://www.teepublic.com/t-shirt/103743664-jaytree-mystery-society-follow-the-clues"
        matches=[a for a in parser.links if a.get("href")==url]
        self.assertEqual(len(matches),1)
        self.assertEqual(matches[0].get("data-placement"),"teepublic_marketplace")
        self.assertNotIn("redbubble.com",page)
