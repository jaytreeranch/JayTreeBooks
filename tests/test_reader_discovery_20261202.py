import importlib.util
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("rank", ROOT / "scripts/amazon_rank_tracker.py")
rank = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rank)

class ReaderDiscoveryTests(unittest.TestCase):
    def test_catalog_links(self):
        page = (ROOT / "reading-guides.html").read_text(encoding="utf-8")
        for name in ("second-draft", "the-hollow-year", "the-hollow-bell", "the-hollow-bell-novella", "the-correction", "the-absconding"):
            path = f"books/{name}.html"
            self.assertIn(f'href="/{path}"', page)
            self.assertTrue((ROOT / path).is_file())
        self.assertIn("Browse All Six Editions", page)

    def test_portfolio_without_extra_requests(self):
        self.assertEqual(len(rank.BOOKS), 6)
        self.assertEqual(len(rank.BOOK_BY_ASIN), 6)
        self.assertEqual(len(rank.DEFAULT_KEYWORDS), 25)
        self.assertTrue(rank.RELEVANT_KEYWORDS["B0HD2H8586"].issubset(rank.DEFAULT_KEYWORDS))

    def test_failure_is_not_a_numeric_rank(self):
        rows = rank.failure_rows("cold case mystery", "api_error")
        self.assertEqual(len(rows), 6)
        self.assertTrue(all(row["organic_rank"] is None and row["status"] == "api_error" for row in rows))

if __name__ == "__main__":
    unittest.main()
