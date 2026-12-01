import unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
class AudiobookRefundPolicyTests(unittest.TestCase):
    def test_policy_and_contact(self):
        text = (ROOT / "terms.html").read_text(encoding="utf-8")
        self.assertIn('id="audiobook-refunds"', text)
        self.assertIn("Digital audiobook purchases are generally final once downloaded. Refund requests involving defective files, duplicate purchases or technical problems will be reviewed individually. Customers may contact JayTree Books for assistance. Applicable consumer protection rights remain unaffected.", text)
        self.assertIn("https://shop.jaytreebooks.com/contact", text)
    def test_discovery_and_preserved_purchase_links(self):
        text = (ROOT / "audiobooks.html").read_text(encoding="utf-8")
        self.assertIn('href="terms.html#audiobook-refunds"', text)
        self.assertIn('href="https://shop.jaytreebooks.com/"', text)
        for product_id in ("0BeoF", "EWc5q", "GejHn", "OPaGw", "q3GfL", "Zf7tv"):
            self.assertIn("https://payhip.com/b/" + product_id, text)