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
        self.assertEqual(len(catalog["products"]), 12)
        self.assertEqual(page.count('class="merch-card"'), 12)
        for row in catalog["products"]:
            self.assertIn(catalog["store"] + "/products/" + row["slug"], page)
        for name in ("home-v2.html", "books.html", "audiobooks.html", "samples.html"):
            source = (ROOT / name).read_text(encoding="utf-8")
            self.assertGreaterEqual(source.count('href="merch.html"'), 2)
