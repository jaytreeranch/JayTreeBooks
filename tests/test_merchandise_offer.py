from pathlib import Path
import unittest
from html.parser import HTMLParser

ROOT = Path(__file__).resolve().parents[1]
URL = "https://jaytree-marketplace-shop.fourthwall.com/collections/apparel-gifts"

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
        matches = [x for x in parser.links if x.get("href") == URL]
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0].get("data-placement"), "home_merchandise")
        self.assertEqual(html.count('id="merchandise"'), 1)
        self.assertIn("$4.99 each", html)
        self.assertIn('href="https://shop.jaytreebooks.com/b/8zbFB"', html)
