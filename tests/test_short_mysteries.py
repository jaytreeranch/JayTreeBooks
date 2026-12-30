import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sync_youtube_uploads as yt_sync


class ShortMysteriesTests(unittest.TestCase):
    def test_homepage_shows_streaming_season_and_four_realistic_upcoming_seasons(self):
        home = (ROOT / "home-v2.html").read_text(encoding="utf-8")
        self.assertIn('id="short-mysteries"', home)
        self.assertIn('href="short-mysteries.html"', home)
        self.assertIn("https://www.youtube.com/playlist?list=PLUlcKzRxeE-o", home)
        self.assertIn("https://www.youtube.com/@JayTreeBooks?sub_confirmation=1", home)
        self.assertIn("short-mysteries.js", home)
        for img in (
            "images/short-mysteries/hbs-s1e01-cover.webp",
            "images/short-mysteries/hbs-s1e02-cover.webp",
            "images/short-mysteries/hbs-s1e03-cover.webp",
            "images/short-mysteries/the-absconding-realistic.webp",
            "images/short-mysteries/the-hollow-year-realistic.webp",
            "images/short-mysteries/second-draft-realistic.webp",
            "images/short-mysteries/the-correction-realistic.webp",
        ):
            self.assertIn(img, home)
            self.assertTrue((ROOT / img).is_file(), img)
        for slug in ("the-absconding", "the-hollow-year", "second-draft", "the-correction"):
            self.assertIn(f'href="short-mysteries.html#{slug}"', home)
        # Keep exactly one <footer> so pwa.js attaches Install App only to the site footer
        self.assertEqual(home.count("<footer"), 1)

    def test_short_mysteries_hub_is_complete_and_distinct_from_animated_series(self):
        page = (ROOT / "short-mysteries.html").read_text(encoding="utf-8")
        self.assertIn('<link rel="canonical" href="https://jaytreebooks.com/short-mysteries.html">', page)
        self.assertIn('images/social/previews/short-mysteries.jpg', page)
        self.assertIn('aria-current="page">Short Mysteries</a>', page)
        self.assertIn('data-sm-episode-grid="the-hollow-bell"', page)
        for vid in ("kItvoy6R9Ss", "ETkZanOrWRU", "zexZ0LL8iLI"):
            self.assertIn(vid, page)
        # Never link the separate animated-vs-realistic vote video inside Season 1
        self.assertNotIn("S0Zp5Pm06zo", page)
        # Explicitly distinguish from full-length animated mini-series
        self.assertIn('href="animated-series.html"', page)
        self.assertIn("photorealistic live-action look", page)
        self.assertIn("AI video tools", page)
        self.assertEqual(page.count("<footer"), 1)
        # Verify valid JSON-LD structured data for Google & AI search discovery
        self.assertIn("JAYTREE_SHORT_MYSTERIES_SCHEMA_START", page)
        block = page.split("JAYTREE_SHORT_MYSTERIES_SCHEMA_START -->", 1)[1].split("<!-- JAYTREE_SHORT_MYSTERIES_SCHEMA_END", 1)[0]
        raw_json = block.split('<script type="application/ld+json">', 1)[1].split("</script>", 1)[0]
        schema = json.loads(raw_json)
        types = {node.get("@type") for node in schema["@graph"]}
        self.assertTrue({"WebPage", "BreadcrumbList", "ItemList", "VideoObject"}.issubset(types))
        video_ids = {node["embedUrl"].rsplit("/", 1)[-1] for node in schema["@graph"] if node.get("@type") == "VideoObject"}
        self.assertTrue({"kItvoy6R9Ss", "ETkZanOrWRU", "zexZ0LL8iLI"}.issubset(video_ids))

    def test_book_pages_have_prominent_youtube_buttons_and_short_mystery_callouts(self):
        css = (ROOT / "cinematic-site-v2.css").read_text(encoding="utf-8")
        self.assertIn('a[data-track="trailer_youtube"]', css)
        self.assertIn(".jt-btn.youtube", css)
        for slug in ("the-hollow-bell", "the-absconding", "the-hollow-year", "second-draft", "the-correction"):
            book_html = (ROOT / f"books/{slug}.html").read_text(encoding="utf-8")
            with self.subTest(book=slug):
                self.assertIn('id="short-mystery-callout"', book_html)
                self.assertIn(f'href="../short-mysteries.html#{slug}"', book_html)
                self.assertIn("https://www.youtube.com/@JayTreeBooks?sub_confirmation=1", book_html)
        hb_html = (ROOT / "books/the-hollow-bell.html").read_text(encoding="utf-8")
        self.assertIn("https://www.youtube.com/playlist?list=PLUlcKzRxeE-o", hb_html)
        self.assertIn('id="animated-mini-series"', hb_html)

    def test_youtube_sync_parses_new_episodes_and_ignores_vote_and_trailers(self):
        self.assertEqual(
            yt_sync._parse_short_mystery("Who Was Waiting at the Door? | The Hollow Bell S1 E4"),
            ("the-hollow-bell", 1, 4),
        )
        self.assertEqual(
            yt_sync._parse_short_mystery("The Bees Left First | The Absconding Season 1 Episode 1"),
            ("the-absconding", 1, 1),
        )
        self.assertIsNone(yt_sync._parse_short_mystery("Animated or Realistic? Vote A or B | The Hollow Bell"))
        self.assertIsNone(yt_sync._parse_short_mystery("The Hollow Bell | Official Trailer | Animated Mini-Series"))
        self.assertIsNone(yt_sync._parse_short_mystery("The Absconding | Official Book Trailer"))

        base = json.loads((ROOT / "data/youtube-sync.json").read_text(encoding="utf-8"))
        reg = copy.deepcopy(base)
        entries = [
            {
                "video_id": "newEp04Test",
                "title": "The Door Was Open | The Hollow Bell S1 E4",
                "url": "https://www.youtube.com/watch?v=newEp04Test",
                "published": "2026-12-31T18:00:00+00:00",
            },
            {
                "video_id": "S0Zp5Pm06zo",
                "title": "Animated or Realistic? Vote | The Hollow Bell",
                "url": "https://www.youtube.com/watch?v=S0Zp5Pm06zo",
                "published": "2026-12-30T18:00:00+00:00",
            },
            {
                "video_id": "absEp01Test",
                "title": "Fifty Years of Silence | The Absconding S1 E1",
                "url": "https://www.youtube.com/watch?v=absEp01Test",
                "published": "2027-01-15T18:00:00+00:00",
            },
        ]
        changed = yt_sync._update_registry(reg, entries)
        self.assertTrue(changed)
        hb_eps = reg["short_mysteries"]["the-hollow-bell"]["seasons"]["1"]["episodes"]
        # Keeps pre-existing Eps 1-3 AND appends Ep 4, without adding vote video
        self.assertEqual([e["episode"] for e in hb_eps], [1, 2, 3, 4])
        self.assertEqual(hb_eps[0]["cover"], "images/short-mysteries/hbs-s1e01-cover.webp")
        self.assertEqual(hb_eps[3]["url"], "https://youtube.com/shorts/newEp04Test")
        self.assertNotIn("S0Zp5Pm06zo", json.dumps(reg["short_mysteries"]))
        # Absconding Episode 1 is tracked under short_mysteries and does NOT hijack books trailer
        abs_eps = reg["short_mysteries"]["the-absconding"]["seasons"]["1"]["episodes"]
        self.assertEqual([e["episode"] for e in abs_eps], [1])
        self.assertNotIn("the-absconding", reg["books"])


if __name__ == "__main__":
    unittest.main()
