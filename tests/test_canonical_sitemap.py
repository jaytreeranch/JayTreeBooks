import re
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://jaytreebooks.com"
sys.path.insert(0, str(ROOT / "scripts"))
from seo_content_cleanup import SITEMAP_PATHS
from build_sitewide_preview import header

class CanonicalSitemapTests(unittest.TestCase):
    def test_sitemap_matches_maintenance_source(self):
        urls = [n.text for n in ET.parse(ROOT / "sitemap.xml").iter() if n.tag.endswith("}loc")]
        self.assertEqual(len(urls), len(set(urls)))
        self.assertEqual(set(urls), {SITE + "/" + route for route, _ in SITEMAP_PATHS})
        for route, file in SITEMAP_PATHS:
            text = (ROOT / file).read_text(encoding="utf8")
            self.assertEqual(re.findall(r'<link rel="canonical" href="([^"]+)"', text), [SITE + "/" + route], file)
            self.assertNotRegex(text, r'<meta[^>]+name="robots"[^>]+content="[^"]*noindex', file)

    def test_home_navigation_uses_canonical_route(self):
        for prefix in ("", "../"):
            rendered = header(root=prefix)
            self.assertIn('href="/" aria-label="JayTree Books home"', rendered)
            self.assertNotIn("home-v2.html", rendered)
            self.assertIn('href="/">Home</a>', rendered)
        for file in ROOT.rglob("*.html"):
            if ".git" not in file.parts:
                self.assertNotRegex(file.read_text(encoding="utf8"), r'href="(?:\.\./)?home-v2\.html"', str(file))

if __name__ == "__main__":
    unittest.main()
