"""Read-only public catalog reconciliation. Never changes seller listings or live site."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from urllib.parse import urlparse
from urllib.request import Request, urlopen
from build_merch_catalog import ROOT, STORE, validate

COLLECTION = STORE + "/collections/apparel-gifts"
# Both hosts are verified as domains of the same Fourthwall shop.
PRODUCT_HOSTS = {urlparse(STORE).netloc, "jaytree-marketplace-shop.fourthwall.com"}
class PublicPage(HTMLParser):
    def __init__(self):
        super().__init__()
        self.slugs = []
        self.pagination = False
        self.blocks = []
        self.buffer = None
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "a":
            href = a.get("href","")
            if "tile" in a.get("class","").split():
                match = re.fullmatch(r"/products/([a-z0-9]+(?:-[a-z0-9]+)*)",href)
                if not match:
                    raise ValueError("Unexpected collection tile")
                self.slugs.append(match.group(1))
            if "next" in a.get("rel","").split() or re.search(r"[?&]page=\d+",href):
                self.pagination = True
        if tag == "script" and a.get("type") == "application/ld+json":
            self.buffer = []
    def handle_data(self,data):
        if self.buffer is not None:
            self.buffer.append(data)
    def handle_endtag(self,tag):
        if tag == "script" and self.buffer is not None:
            self.blocks.append(json.loads("".join(self.buffer)))
            self.buffer = None

def fetch(url):
    with urlopen(Request(url,headers={"User-Agent":"JayTreeCatalogCheck/1.0","Accept-Language":"en-US"}),timeout=15) as response:
        if response.geturl() != url or response.status != 200:
            raise ValueError("Unexpected public redirect or status")
        raw=response.read(2_000_001)
        if len(raw)>2_000_000: raise ValueError("Page exceeds bounded size")
        return raw.decode("utf-8")

def parse_collection(text):
    p=PublicPage(); p.feed(text)
    if p.pagination or not p.slugs or len(set(p.slugs))!=len(p.slugs) or len(p.slugs)>50:
        raise ValueError("Incomplete, paginated, duplicate or empty collection: manual review")
    return p.slugs

def parse_product(text,slug):
    p=PublicPage();p.feed(text)
    products=[b for b in p.blocks if isinstance(b,dict) and b.get("@type")=="Product"]
    if len(products)!=1: raise ValueError("Missing unique product schema: "+slug)
    obj=products[0]; url=STORE+"/products/"+slug
    canonical=urlparse(obj.get("mainEntityOfPage",{}).get("@id",""))
    if canonical.scheme!="https" or canonical.netloc not in PRODUCT_HOSTS or canonical.path!="/products/"+slug or canonical.query or canonical.fragment or obj.get("brand",{}).get("name")!="JayTree Marketplace":
        raise ValueError("Product identity mismatch: "+slug)
    offers=obj.get("offers")
    if not isinstance(offers,list) or not offers: raise ValueError("Missing offers: "+slug)
    available=[]
    for o in offers:
        parsed=urlparse(o["url"])
        if o["priceCurrency"]!="USD" or parsed.scheme!="https" or parsed.netloc not in PRODUCT_HOSTS or parsed.path!="/products/"+slug:
            raise ValueError("Unexpected variant currency or URL")
        status=o["availability"]
        if status not in ("https://schema.org/InStock","https://schema.org/OutOfStock","https://schema.org/SoldOut"):
            raise ValueError("Unexpected availability: "+status)
        price=Decimal(o["price"])
        if not price.is_finite() or price<=0 or price!=price.quantize(Decimal(".01")):
            raise ValueError("Invalid price")
        if status.endswith("/InStock"): available.append(price)
    images=obj["image"]
    if not isinstance(images,list) or not images: raise ValueError("No product image")
    img=urlparse(images[0])
    if img.scheme!="https" or img.netloc!="imgproxy.fourthwall.dev" or "/enc/" not in img.path or not img.path.endswith(".jpg"):
        raise ValueError("Unexpected image source")
    price=None if not available else ("From " if min(available)!=max(available) else "")+f"${min(available):.2f}"
    return {"slug":slug,"name":obj["name"],"price":price,"image":images[0]}

def reconcile(old,live):
    expected={p["slug"]:p for p in validate(old)}
    actual={p["slug"]:p for p in live}
    changes=[]
    for slug in sorted(expected.keys()-actual.keys()): changes.append({"slug":slug,"change":"not_in_collection"})
    for slug in sorted(actual.keys()-expected.keys()): changes.append({"slug":slug,"change":"new_product","public":actual[slug]})
    for slug in sorted(expected.keys() & actual.keys()):
        a,b=expected[slug],actual[slug]
        for key in ("name","price"):
            if a[key]!=b[key]:changes.append({"slug":slug,"change":key,"previous":a[key],"public":b[key]})
        # Compare image only after source is known to be the same public proxy.
        # Existing CDN URLs cannot be mapped to signed proxy URLs without seller API.
        if a["image"].startswith("https://imgproxy.fourthwall.dev/") and a["image"]!=b["image"]:
            changes.append({"slug":slug,"change":"image","public":b["image"]})
    return changes

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--report",type=Path,help="Optional local report path; never writes website files")
    args=parser.parse_args()
    old=json.loads((ROOT/"data/merch-catalog.json").read_text(encoding="utf-8"))
    slugs=parse_collection(fetch(COLLECTION))
    with ThreadPoolExecutor(max_workers=3) as pool:
        live=list(pool.map(lambda slug:parse_product(fetch(STORE+"/products/"+slug),slug),slugs))
    changes=reconcile(old,live)
    report={"collection":COLLECTION,"public_count":len(live),"available_count":sum(p["price"] is not None for p in live),"changes":changes,"image_comparison":"Only comparable when the stored image is also the storefront proxy; CDN-to-proxy equality not asserted."}
    result=json.dumps(report,ensure_ascii=True,indent=2)
    if args.report:args.report.write_text(result+"\n",encoding="utf-8")
    print(result)
    if changes:raise SystemExit(2)
if __name__=="__main__": main()
