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
        editions=[{"url":record["goodreads_url"],"format":record["goodreads_format"],"asin":record["goodreads_asin"]}]+record.get("goodreads_additional_editions",[])
        seen_formats=set()
        seen_ids=set()
        seen_urls=set()
        links=[]
        for item in sorted(editions,key=lambda x:("Kindle","Paperback","Hardcover").index(x["format"])):
            url,fmt,asin=item["url"],item["format"],item["asin"]
            if (not re.fullmatch(r"https://www\.goodreads\.com/book/show/[0-9]+",url)
                or not re.fullmatch(r"[A-Z0-9]{10}",asin)
                or fmt not in ("Paperback","Hardcover","Kindle")
                or fmt in seen_formats or asin in seen_ids or url in seen_urls
                or (fmt=="Kindle" and book["amazon_url"].rstrip("/").split("/")[-1]!=asin)):
                raise ValueError("Unverified or duplicate Goodreads edition")
            seen_formats.add(fmt);seen_ids.add(asin);seen_urls.add(url)
            links.append('<a class="cta" href="'+escape(url,quote=True)+'" target="_blank" rel="noopener noreferrer">View '+escape(title)+' on Goodreads ('+escape(fmt)+')</a>')
        section='<section class="book-section" id="goodreads-edition"><h2>Find this book on Goodreads</h2><p>Explore the verified edition records for '+escape(title)+' by JayTree Books. Goodreads lists formats separately; only confirmed records are linked here.</p>'+''.join('<p>'+link+'</p>' for link in links)+'</section>'
        p=root/book["book_page"]
        outputs[p]=replace_section(p.read_text(encoding="utf-8"),"GOODREADS_EDITION",section)
        if book["audiobook_status"]!="available":continue
        guide='<section class="site-note" id="listening-guide"><h2>Listening guide: '+escape(title)+'</h2><p><strong>'+escape(record["genre"])+'</strong></p><p>'+escape(book["description"])+'</p><p>'+escape(record["listening_prompt"])+'</p><p>Hear the free Vivian Arlow sample above. The complete digital audiobook is available through the audiobook catalog. This spoiler-free guide introduces the story premise; it is not a transcript.</p><p><a href="../'+escape(book["book_page"],quote=True)+'" data-track="audio_book_page">Explore the book</a> | <a href="../audiobooks/'+escape(slug,quote=True)+'.html">Find the complete audiobook</a> | <a href="../reading-guides.html#audiobook-listening-guides">More listening guides</a></p></section>'
        p=root/book["sample_page"]
        outputs[p]=replace_section(p.read_text(encoding="utf-8"),"LISTENING_GUIDE",guide)
        cards.append('<article class="guides-card"><h3><a href="/'+escape(book["sample_page"],quote=True)+'">'+escape(title)+'</a></h3><p><strong>'+escape(record["genre"])+'</strong></p><p>'+escape(record["listening_prompt"])+'</p><a href="/'+escape(book["sample_page"],quote=True)+'#listening-guide">Listen and explore the guide</a></article>')
    p=root/"reading-guides.html"
    content='<section class="guide-book-links" id="audiobook-listening-guides"><h2>Psychological mystery audiobook listening guides</h2><p>Choose a mystery by its central clue, hear the free Vivian Arlow audio sample and discover the full audiobook edition. These guides discuss the premise without revealing the solution.</p><div class="guides-grid">'+"".join(cards)+'</div><p><a href="/audiobooks.html">Browse all available mystery audiobooks</a></p></section>'
    comparison = """<section class="guide-book-links" id="choose-by-clue"><h2>Choose your next mystery by the clue you distrust</h2><p>These recommendations compare JayTree's own catalog, not independent reviews or popularity rankings. Each story uses a different central uncertainty.</p><div class="guides-grid">"""
    for b in catalog:
        if b["audiobook_status"]=="available":
            title=b["title"]+(" ("+b["edition"]+")" if b["edition"]!="Novel" else "")
            comparison += '<article class="guides-card"><h3>'+escape(title)+'</h3><p>'+escape(data[b["slug"]]["genre"])+'</p><p>'+escape(b["tagline"])+'</p><a href="/audiobooks/'+escape(b["slug"],quote=True)+'.html">Explore this audiobook</a></article>'
    comparison += '</div></section>'
    article = """<article class="guide-book-links" id="reading-unreliable-evidence"><h2>How to read a mystery when the evidence itself is unreliable</h2><p>Most mysteries invite us to ask who committed a crime. A psychological mystery can make that question harder by challenging the evidence we use to answer it. A witness may be mistaken, an old letter may have been written for an audience we do not understand, or a familiar room may no longer fit the account of what happened there.</p><h3>Separate what happened from what someone believes</h3><p>Keep a short mental ledger: what did you actually observe as a reader, what did a character report, and what did you infer? These are different kinds of clues. A contradiction between two accounts is evidence of a disagreement, not proof that either account is deliberately false.</p><h3>Look for a clue with an independent source</h3><p>A document is more useful when its origin and history are clear. A second witness is only independent if their account did not come from the first. When a mystery offers a repeated phrase, a missing name, or a changed record, ask whether several clues really corroborate each other or merely repeat the same story. This approach works particularly well for the archival uncertainty in <a href="/books/the-correction.html">The Correction</a> and the disappearances in <a href="/books/the-hollow-year.html">The Hollow Year</a>.</p><h3>Resist solving the atmosphere</h3><p>A sinister setting can make innocent details look threatening. Keep track of the difference between a feeling of danger and a demonstrated event. Local legends may influence what people remember, hide, or interpret. The winter landscape of <a href="/books/the-hollow-bell.html">The Hollow Bell</a> and the family secrets of <a href="/books/the-absconding.html">The Absconding</a> invite readers to consider those possibilities without assuming that atmosphere supplies an explanation.</p><h3>Try the same method while listening</h3><p>A narrator's delivery can guide attention, but tone is not testimony. During an audiobook preview, notice which details the story makes explicit and which you supply yourself. Pause before committing to a theory. A good mystery rewards the distinction between suspicion and proof; an unsettling ending may leave room for interpretation even after its central human conflict becomes clearer.</p><p>Begin with a <a href="/audiobooks.html">free audiobook sample</a> or use the comparison above to choose a premise. This original reader guide contains no manuscript excerpts or spoilers.</p></article>"""
    edition_guide = '''<article class="guide-book-links" id="novel-or-novella"><h2>Should you start with the novel or the novella?</h2><p>A shorter mystery is not necessarily an easier mystery. A novella can concentrate attention on a few people, a central question and the details that complicate it. A novel has more space for the consequences of an investigation: the history of a place, relationships under pressure and the meaning of clues revisited later.</p><h3>Choose by the experience you want</h3><p>If you want a compact introduction to Millbrook Falls, start with <a href="/books/the-hollow-bell-novella.html">The Hollow Bell novella</a>. If you want the longer telling of the mystery, choose <a href="/books/the-hollow-bell.html">The Hollow Bell full novel</a>. These are two tellings of the Millbrook Falls mystery, not consecutive installments. You do not need to finish both in order to explore the other JayTree stories.</p><h3>Listen before deciding</h3><p>Compare the free samples for the <a href="/audiobooks/the-hollow-bell-novella.html">novella audiobook</a> and the <a href="/audiobooks/the-hollow-bell.html">full novel audiobook</a>. Notice which opening makes you want to follow the investigation. Both available audio editions feature Vivian Arlow, a digitally generated narration voice. A free sample is a preview, not the complete audiobook. The separate audiobook purchase pages describe the complete audio editions.</p><h3>Try a different kind of uncertainty next</h3><p>If you are drawn to the question of whether a clue can change reality, explore <a href="/books/second-draft.html">Second Draft</a>, where rehearsing conversations begins to change events, or <a href="/books/the-correction.html">The Correction</a>, where a correction slip alters the town's remembered history. If you prefer a disappearance that challenges memory itself, explore <a href="/books/the-hollow-year.html">The Hollow Year</a>. For a family mystery shaped by an inherited ritual, try <a href="/books/the-absconding.html">The Absconding</a>. Each recommendation describes a story premise rather than a solution.</p></article>'''
    outputs[p]=replace_section(p.read_text(encoding="utf-8"),"AUDIOBOOK_GUIDES",content+comparison+article+edition_guide)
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
