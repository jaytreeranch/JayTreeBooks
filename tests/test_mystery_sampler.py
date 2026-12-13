"""Protect the signed-out offer destinations and the spoiler-free sample."""
import re
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SHOP = "https://shop.jaytreebooks.com/b/"


class PromoLinks(HTMLParser):
    def __init__(self, name):
        super().__init__()
        self.links = []
        self.source = (ROOT / name).read_text(encoding="utf-8")
        self.feed(self.source)

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.links.append(dict(attrs))


class MysterySampler(unittest.TestCase):
    def check_link(self, page, target, event, position):
        links = [a for a in page.links if a.get("data-placement") == position]
        self.assertEqual(len(links), 1)
        self.assertEqual(links[0]["href"], target)
        self.assertEqual(links[0]["data-track"], event)
        self.assertIn('src="storefront-v2.js"', page.source)
        self.assertNotEqual(event, "purchase")

    def test_preview_and_bundle(self):
        page = PromoLinks("samples.html")
        self.check_link(page, SHOP + "8zbFB", "audiobook_bundle_offer", "samples_bundle")
        self.check_link(page, "audio/book-2-sample.html", "audio_preview", "samples_bundle_preview")
        self.assertIn("Get all six for $7.99", page.source)
        self.assertIn("Save $3.95", page.source)
        self.assertIn('id="listen-tonight"', page.source)
        self.assertIn('href="experiences-v2.html#platform-puzzle"', page.source)

    def test_paid_files_stay_private(self):
        page = PromoLinks("experiences-v2.html")
        self.check_link(page, SHOP + "29gdG", "digital_product_click", "platform_puzzle")
        self.check_link(page, SHOP + "doO1r", "digital_product_click", "platform_case")
        self.assertIn('id="platform-puzzle"', page.source)
        self.assertIn('href="samples.html#listen-tonight"', page.source)
        self.assertNotRegex(page.source, r"(?i)Train-Escape-Room\.zip|The_Missing_Meridian\.pdf")

    def test_free_sample_is_solvable_and_solution_starts_closed(self):
        page = PromoLinks("experiences-v2.html")
        rows = re.findall(
            r"<tr><td>(\d:\d\d) PM</td><td>([A-Z]+)</td><td>(\d)</td></tr>",
            page.source,
        )
        self.assertEqual(len(rows), 3)
        answer = "".join(word[int(n) - 1] for _, word, n in sorted(rows))
        self.assertEqual(answer, "TEA")
        self.assertRegex(page.source, r"<details><summary>Reveal the caf&eacute; name</summary>\s*<p><strong>TEA\.")
