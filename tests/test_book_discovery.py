import unittest
import json
from pathlib import Path
from scripts.build_book_discovery import build, ROOT

class BookDiscoveryTests(unittest.TestCase):
    def test_generated_sections_in_sync(self):
        result=build(ROOT)
        self.assertEqual(len(result),13)
        for path,text in result.items():
            self.assertEqual(path.read_text(encoding="utf-8"),text)
    def test_exact_edition_links_and_truthful_guides(self):
        records=json.loads((ROOT/"data/book-discovery.json").read_text(encoding="utf-8"))
        catalog=json.loads((ROOT/"data/storefront-catalog.json").read_text(encoding="utf-8"))["books"]
        self.assertEqual(len(records),6)
        self.assertEqual(len({r["goodreads_url"] for r in records.values()}),6)
        for b in catalog:
            r=records[b["slug"]]
            book=(ROOT/b["book_page"]).read_text(encoding="utf-8")
            sample=(ROOT/b["sample_page"]).read_text(encoding="utf-8")
            self.assertIn(r["goodreads_url"],book)
            self.assertIn(r["goodreads_format"],book)
            self.assertEqual(book.count('id="goodreads-edition"'),1)
            self.assertEqual(sample.count('id="listening-guide"'),1)
            self.assertIn("not a transcript",sample)
            self.assertIn(b["payhip_url"],sample)
        home=(ROOT/"home-v2.html").read_text(encoding="utf-8")
        self.assertIn("6 Kindle Unlimited editions",home)

    def test_all_fifteen_verified_format_links(self):
        records=json.loads((ROOT/"data/book-discovery.json").read_text(encoding="utf-8"))
        catalog=json.loads((ROOT/"data/storefront-catalog.json").read_text(encoding="utf-8"))["books"]
        urls=set()
        ids=set()
        for book in catalog:
            r=records[book["slug"]]
            editions=[{"url":r["goodreads_url"],"format":r["goodreads_format"],"asin":r["goodreads_asin"]}]+r.get("goodreads_additional_editions",[])
            page=(ROOT/book["book_page"]).read_text(encoding="utf-8")
            self.assertEqual(len({x["format"] for x in editions}),len(editions))
            for item in editions:
                self.assertNotIn(item["url"],urls)
                self.assertNotIn(item["asin"],ids)
                urls.add(item["url"]);ids.add(item["asin"])
                self.assertEqual(page.count('href="'+item["url"]+'"'),1)
                if item["format"]=="Kindle":self.assertTrue(book["amazon_url"].endswith(item["asin"]))
        self.assertEqual(len(urls),15)

    def test_novel_or_novella_guide_distinguishes_editions_and_preview(self):
        page=(ROOT/"reading-guides.html").read_text(encoding="utf-8")
        self.assertEqual(page.count('id="novel-or-novella"'),1)
        guide=page.split('id="novel-or-novella"',1)[1].split('</article>',1)[0]
        for slug in ("the-hollow-bell","the-hollow-bell-novella"):
            for kind in ("books","audiobooks"):
                route=f"{kind}/{slug}.html"
                self.assertIn(f'href="/{route}"',guide)
                self.assertTrue((ROOT/route).is_file())
        self.assertIn("not consecutive installments",guide)
        self.assertIn("digitally generated narration",guide)
        self.assertIn("not the complete audiobook",guide)
