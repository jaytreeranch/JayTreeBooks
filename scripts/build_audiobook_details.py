"""Build standalone audio product pages from the approved catalog."""
import argparse,json,re
from datetime import date
from pathlib import Path
from html import escape as e
from build_sitewide_preview import header,footer,ANALYTICS
from build_storefront_catalog import audiobook_discovery,validate
ROOT=Path(__file__).resolve().parents[1]
ORIGIN="https://jaytreebooks.com/"
def route(b):return "audiobooks/"+b["slug"]+".html"
def make_page(b,record,root):
    title=b["title"]+(" ("+b["edition"]+")" if b["edition"]!="Novel" else "")
    full=title+" Audiobook | JayTree Books"
    url=ORIGIN+route(b)
    price="$"+format(float(b["audiobook_price_usd"]),".2f")
    desc=b["description"]+" Hear a free Vivian Arlow preview. Complete MP3 and chaptered M4B audiobook for "+price+"."
    cover=b.get("audio_cover") or b["cover"]
    assert all((root/p).is_file() for p in (cover,b["book_page"],b["sample_page"]))
    graph=json.loads(re.search(r'<script[^>]+>(.*?)</script>',audiobook_discovery("</head>",[b]),re.S)[1])["@graph"]
    entity=next(n for n in graph if n["@type"]=="Audiobook")
    entity["url"]=url
    schema=json.dumps({"@context":"https://schema.org","@graph":[entity,{"@type":"WebPage","@id":url+"#page","url":url,"name":full,"mainEntity":{"@id":entity["@id"]}}]},ensure_ascii=False,separators=(",",":")).replace("<","\\u003c")
    slug=e(b["slug"])
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(full)}</title><meta name="description" content="{e(desc)}">
<link rel="canonical" href="{e(url)}"><meta name="robots" content="index,follow">
<meta property="og:type" content="website"><meta property="og:url" content="{e(url)}"><meta property="og:title" content="{e(full)}"><meta property="og:description" content="{e(desc)}"><meta property="og:image" content="{e(ORIGIN+cover)}"><meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="/favicon.png"><link rel="stylesheet" href="../storefront-v2.css"><link rel="stylesheet" href="../cinematic-site-v2.css"><link rel="stylesheet" href="../audiobook-detail.css">
<script type="application/ld+json">{schema}</script>
{ANALYTICS}
<script src="../tracking.js" defer></script><script src="../cinematic-site-v2.js" defer></script><script src="../storefront-v2.js" defer></script>
</head><body class="jt-cinematic" data-jt-root="../" data-book="{slug}">
<a class="jt-skip" href="#main">Skip to content</a>{header("audio","../")}
<main id="main"><section class="jt-section"><div class="jt-wrap jt-audio-detail">
<img class="jt-audio-detail-cover" src="../{e(cover)}" width="420" height="420" fetchpriority="high" alt="{e(title)} audiobook cover">
<div><p class="jt-overline">{e(record["genre"])}</p><h1>{e(title)} Audiobook</h1><p>{e(b["description"])}</p>
<p><strong>Complete {e(b["edition"].lower())} narrated by Vivian Arlow</strong> &middot; digitally generated JayTree Books voice.</p>
<p>Instant MP3 and chaptered M4B digital downloads. Current direct price: <strong>{price} USD</strong>.</p>
<div class="jt-actions"><a class="jt-btn primary" href="{e(b["payhip_url"])}" target="_blank" rel="noopener noreferrer" data-track="audiobook_payhip" data-book="{slug}" data-placement="audiobook_detail">Buy complete audiobook &mdash; {price}</a>
<a class="jt-btn secondary" href="../{e(b["sample_page"])}" data-track="audio_preview" data-book="{slug}">Listen to the free sample</a></div>
<p>Checkout is provided by Payhip. No subscription is needed for the audiobook download.</p></div></div></section>
<section class="jt-section"><div class="jt-wrap"><h2>Is this mystery right for you?</h2><p>{e(record["listening_prompt"])}</p><p>Explore the spoiler-free listening guide and the separately published book edition.</p>
<div class="jt-actions"><a class="jt-btn secondary" href="../{e(b["book_page"])}">Explore the book</a><a class="jt-btn secondary" href="../{e(b["sample_page"])}#listening-guide">Listening guide</a><a class="jt-btn secondary" href="../audiobooks.html#{slug}">All audiobooks</a></div></div></section></main>
{footer("../")}</body></html>
'''
def build(root):
    books=validate(json.loads((root/"data/storefront-catalog.json").read_text(encoding="utf-8")))
    data=json.loads((root/"data/book-discovery.json").read_text(encoding="utf-8"))
    active=[b for b in books if b["audiobook_status"]=="available"]
    out={root/route(b):make_page(b,data[b["slug"]],root) for b in active}
    sitemap=root/"sitemap.xml";text=sitemap.read_text(encoding="utf-8")
    for b in active:
        url=ORIGIN+route(b)
        if "<loc>"+url+"</loc>" not in text:
            text=text.replace("</urlset>","  <url><loc>"+url+"</loc><lastmod>"+date.today().isoformat()+"</lastmod></url>\n</urlset>")
    out[sitemap]=text
    return out
def main():
    p=argparse.ArgumentParser();g=p.add_mutually_exclusive_group(required=True);g.add_argument("--write",action="store_true");g.add_argument("--check",action="store_true")
    a=p.parse_args();changed=[]
    for path,text in build(ROOT).items():
        if not path.exists() or path.read_text(encoding="utf-8")!=text:
            changed.append(str(path.relative_to(ROOT)))
            if a.write:path.parent.mkdir(parents=True,exist_ok=True);path.write_text(text,encoding="utf-8")
    print("Audio detail changes:",changed)
    return int(a.check and bool(changed))
if __name__=="__main__":raise SystemExit(main())
