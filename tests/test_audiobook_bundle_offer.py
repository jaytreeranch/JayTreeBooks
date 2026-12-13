import unittest
from pathlib import Path
from html.parser import HTMLParser
ROOT=Path(__file__).resolve().parents[1]
URL="https://shop.jaytreebooks.com/b/8zbFB"
class Links(HTMLParser):
 def __init__(self):
  super().__init__(); self.links=[]
 def handle_starttag(self,tag,attrs):
  if tag=="a": self.links.append(dict(attrs))
class BundleOffer(unittest.TestCase):
 def test_public_bundle(self):
  for name,placement in [("home-v2.html","home_bundle"),("audiobooks.html","audio_bundle")]:
   with self.subTest(name=name):
    html=(ROOT/name).read_text(encoding="utf-8")
    parser=Links(); parser.feed(html)
    links=[a for a in parser.links if a.get("href")==URL]
    self.assertEqual(len(links),1)
    self.assertEqual(links[0].get("data-placement"),placement)
    self.assertIn("Get all six for $7.99",html)
    self.assertIn("save 33%",html)
 def test_individual_purchase_links_unchanged(self):
  parser=Links(); parser.feed((ROOT/"audiobooks.html").read_text(encoding="utf-8"))
  individual={a.get("href") for a in parser.links if a.get("data-track")=="audiobook_payhip"}
  self.assertEqual(len(individual),6)
  self.assertNotIn(URL,individual)
