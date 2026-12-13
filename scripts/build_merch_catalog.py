"""Render public merchandise from a verified seller snapshot; no network or writes unless --write."""
import argparse
from datetime import date
import html
import json
from pathlib import Path
import re
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
STORE = "https://jaytree-marketplace-shop.fourthwall.com"
START = "<!-- MERCH_CATALOG_START -->"
END = "<!-- MERCH_CATALOG_END -->"
GROUPS = {"Apparel": ("T-shirt", "Hoodie"), "Coffee mugs": ("Mug",),
          "Collectible stickers": ("Sticker",), "Notebooks & totes": ("Notebook", "Tote")}
def esc(s):
    return html.escape(s, quote=True)
def validate(data):
    assert data["store"] == STORE, "Unexpected storefront"
    date.fromisoformat(data["checked"])
    products = data["products"]
    assert products, "Empty catalog: preserve prior snapshot for manual review"
    seen = set()
    for p in products:
        assert set(p) == {"name","slug","image","price","design","category"}
        assert re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*",p["slug"])
        assert p["slug"] not in seen, "Duplicate product"
        seen.add(p["slug"])
        assert p["name"].strip() and p["design"].strip()
        image = urlparse(p["image"])
        assert image.scheme == "https" and image.netloc == "cdn.fourthwall.com"
        assert image.path.startswith("/customizations/sh_1e828868-7049-4f76-ab8c-581ddc16d2dc/")
        assert re.fullmatch(r"(?:From )?\$\d+\.\d{2}",p["price"])
        assert p["category"] in {k for group in GROUPS.values() for k in group}, "Unknown product category"
    return products
def render(data):
    rows=validate(data)
    def opts(values):
        return "".join("<option>"+esc(v)+"</option>" for v in sorted(set(values)))
    sections=['<section class="jt-section"><div class="jt-wrap"><h2>Choose your design</h2><div class="merch-filter"><label>Artwork<select id="merch-design"><option value="">All artwork</option>'+opts(p["design"] for p in rows)+'</select></label><label>Product<select id="merch-kind"><option value="">All products</option>'+opts(p["category"] for p in rows)+'</select></label></div><p id="merch-result" role="status">'+str(len(rows))+' available products</p></div></section>']
    for title,kinds in GROUPS.items():
        cards=[]
        for row in rows:
            if row["category"] not in kinds: continue
            n,slug,img,price,design,kind=(esc(row[key]) for key in ("name","slug","image","price","design","category"))
            cards.append(f'<article class="merch-card" data-design="{design}" data-kind="{kind}"><img src="{img}" alt="{n}" loading="lazy" decoding="async" width="480" height="480"><div class="merch-copy"><h3>{n}</h3><p class="merch-price">{price}</p><p>Made to order · Fourthwall</p><a class="jt-btn primary" href="{STORE}/products/{slug}" data-track="storefront_merchandise" data-placement="merch_catalog" aria-label="Find {n} on Fourthwall">View product</a></div></article>')
        if cards: sections.append(f'<section class="jt-section" aria-label="{esc(title)}"><div class="jt-wrap"><h2>{esc(title)}</h2><div class="merch-grid">'+''.join(cards)+'</div></div></section>')
    return "\n".join(sections)
def build(source,data):
    assert source.count(START)==1 and source.count(END)==1
    begin,tail=source.split(START); _,after=tail.split(END)
    stamp=date.fromisoformat(data["checked"]).strftime("%B %d, %Y").replace(" 0"," ")
    begin,count=re.subn(r"Catalog checked [^<]+?\. Prices in USD",f"Catalog checked {stamp}. Prices in USD",begin)
    assert count==1
    return begin+START+"\n"+render(data)+"\n"+END+after
def main():
    parser=argparse.ArgumentParser()
    g=parser.add_mutually_exclusive_group(required=True); g.add_argument("--write",action="store_true"); g.add_argument("--check",action="store_true")
    args=parser.parse_args()
    p=ROOT/"merch.html"; data=json.loads((ROOT/"data/merch-catalog.json").read_text(encoding="utf-8"))
    src=p.read_text(encoding="utf-8"); out=build(src,data)
    if args.write: p.write_text(out,encoding="utf-8")
    elif src!=out: raise SystemExit("Merchandise catalog out of sync")
    print(f"Verified merchandise catalog: {len(data['products'])} product cards")
if __name__=="__main__":main()
