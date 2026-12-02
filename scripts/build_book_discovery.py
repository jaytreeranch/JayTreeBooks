"""Build reader discovery sections from verified catalog facts, not inferred transcripts."""
import argparse
import json
import re
from html import escape
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def replace_section(text, marker, content):
    start="<!-- JAYTREE_"+marker+"_START -->"
    end="<!-- JAYTREE_"+marker+"_END -->"
    block=start+"\n"+content+"\n"+end
    if start in text:
        if text.count(start)!=1 or text.count(end)!=1:
            raise ValueError("Duplicate generated section "+marker)
        return re.sub(re.escape(start)+r".*?"+re.escape(end),lambda _:block,text,flags=re.S)
    if text.count("</main>")!=1:
        raise ValueError("Expected single main section")
    return text.replace("</main>",block+"\n</main>",1)
def build(root):
    data=json.loads((root/"data/book-discovery.json").read_text(encoding="utf-8"))
    catalog=json.loads((root/"data/storefront-catalog.json").read_text(encoding="utf-8"))["books"]
    outputs={}
    cards=[]
    for book in catalog:
        if book["slug"] not in data or book["book_status"]!="published":
            continue
        slug=book["slug"]; record=data[slug]
        title=book["title"]+(" ("+book["edition"]+")" if book["edition"]!="Novel" else "")
        url=record["goodreads_url"]; fmt=record["goodreads_format"]
        if not re.fullmatch(r"https://www\.goodreads\.com/book/show/[0-9]+",url) or fmt not in ("Paperback","Hardcover","Kindle"):
            raise ValueError("Unverified Goodreads record")
        section='<section class="book-section" id="goodreads-edition"><h2>Find this book on Goodreads</h2><p>View the '+escape(fmt)+' record for '+escape(title)+' by JayTree Books. Goodreads lists individual formats separately.</p><p><a class="cta" href="'+escape(url,quote=True)+'" target="_blank" rel="noopener noreferrer">View '+escape(title)+' on Goodreads ('+escape(fmt)+')</a></p></section>'
        p=root/book["book_page"]
        outputs[p]=replace_section(p.read_text(encoding="utf-8"),"GOODREADS_EDITION",section)
        if book["audiobook_status"]!="available":continue
        guide='<section class="site-note" id="listening-guide"><h2>Listening guide: '+escape(title)+'</h2><p><strong>'+escape(record["genre"])+'</strong></p><p>'+escape(book["description"])+'</p><p>'+escape(record["listening_prompt"])+'</p><p>Hear the free Vivian Arlow sample above. The complete digital audiobook is available through the audiobook catalog. This spoiler-free guide introduces the story premise; it is not a transcript.</p><p><a href="../'+escape(book["book_page"],quote=True)+'">Explore the book</a> | <a href="../audiobooks.html#'+escape(slug,quote=True)+'">Find the complete audiobook</a> | <a href="../reading-guides.html#audiobook-listening-guides">More listening guides</a></p></section>'
        p=root/book["sample_page"]
        outputs[p]=replace_section(p.read_text(encoding="utf-8"),"LISTENING_GUIDE",guide)
        cards.append('<article class="guides-card"><h3><a href="/'+escape(book["sample_page"],quote=True)+'">'+escape(title)+'</a></h3><p><strong>'+escape(record["genre"])+'</strong></p><p>'+escape(record["listening_prompt"])+'</p><a href="/'+escape(book["sample_page"],quote=True)+'#listening-guide">Listen and explore the guide</a></article>')
    p=root/"reading-guides.html"
    content='<section class="guide-book-links" id="audiobook-listening-guides"><h2>Psychological mystery audiobook listening guides</h2><p>Choose a mystery by its central clue, hear the free Vivian Arlow audio sample and discover the full audiobook edition. These guides discuss the premise without revealing the solution.</p><div class="guides-grid">'+"".join(cards)+'</div><p><a href="/audiobooks.html">Browse all available mystery audiobooks</a></p></section>'
    outputs[p]=replace_section(p.read_text(encoding="utf-8"),"AUDIOBOOK_GUIDES",content)
    return outputs
def main():
    parser=argparse.ArgumentParser()
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write",action="store_true")
    mode.add_argument("--check",action="store_true")
    args=parser.parse_args()
    changed=[]
    for p,s in build(ROOT).items():
        if p.read_text(encoding="utf-8")!=s:
            changed.append(str(p.relative_to(ROOT)))
            if args.write:p.write_text(s,encoding="utf-8")
    print("Discovery sections:",len(changed),"changed",", ".join(changed))
    return int(args.check and bool(changed))
if __name__=="__main__":raise SystemExit(main())
