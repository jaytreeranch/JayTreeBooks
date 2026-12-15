"""Produce a validated public merchandise snapshot. Never mutate seller listings."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
from pathlib import Path
from urllib.parse import urlparse
import re
from check_merch_storefront import COLLECTION, STORE, ROOT, fetch, parse_collection, parse_product

KINDS = {"T-Shirt":"T-shirt","Hoodie":"Hoodie","Mug":"Mug","Sticker":"Sticker","Notebook":"Notebook","Tote":"Tote"}
def classify(row,old):
    if row["slug"] in old:
        p=old[row["slug"]]
        return p["design"],p["category"]
    if " — " not in row["name"]:
        raise ValueError("Unknown new merchandise naming: "+row["slug"])
    design,desc=row["name"].split(" — ",1)
    matches=[value for suffix,value in KINDS.items() if desc.lower().endswith(suffix.lower())]
    if len(matches)!=1 or not design.strip(): raise ValueError("Unknown new product type: "+row["slug"])
    return design,matches[0]

def snapshot(previous,live):
    old={r["slug"]:r for r in previous["products"]}
    slugs=[r["slug"] for r in live]
    if not slugs or len(slugs)!=len(set(slugs)) or len(slugs)>50:
        raise ValueError("Unexpected inventory size or duplicate")
    # A missing listing can mean a partial collection response. Require manual review,
    # but known out-of-stock offers present in the collection can be excluded.
    if set(old)-set(slugs):
        raise ValueError("Previously known listing absent from collection: review before removing")
    products=[]
    for row in sorted(live,key=lambda r:r["slug"]):
        design,kind=classify(row,old)
        if row["price"] is None: continue
        if not isinstance(row["name"],str) or not row["name"].strip() or len(row["name"])>180 or not design.strip() or len(design)>100 or kind not in KINDS.values():
            raise ValueError("Invalid display metadata")
        if not re.fullmatch(r"(?:From )?\$[1-9]\d*\.\d{2}",row["price"]):
            raise ValueError("Invalid display price")
        img=urlparse(row["image"])
        if img.scheme!="https" or img.netloc!="imgproxy.fourthwall.dev" or "/enc/" not in img.path or not img.path.endswith(".jpg"):
            raise ValueError("Invalid public image")
        products.append(dict(row,design=design,category=kind))
    if not products: raise ValueError("Refusing empty available catalog")
    return {"schema":1,"store":STORE,"checked":datetime.now(timezone.utc).date().isoformat(),"products":products,"observed_slugs":sorted(slugs)}

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--output",type=Path,required=True)
    ap.add_argument("--previous",type=Path)
    args=ap.parse_args()
    base=json.loads((ROOT/"data/merch-catalog.json").read_text(encoding="utf-8"))
    previous=json.loads(args.previous.read_text(encoding="utf-8")) if args.previous and args.previous.exists() else base
    # Retain all observed IDs from the last snapshot, including unavailable variants.
    known={p["slug"]:p for p in base["products"]}
    known.update({p["slug"]:p for p in previous["products"]})
    for slug in previous.get("observed_slugs",[]):
        if slug not in known: known[slug]={"slug":slug,"design":"","category":""}
    slugs=parse_collection(fetch(COLLECTION))
    with ThreadPoolExecutor(max_workers=3) as pool:
        live=list(pool.map(lambda s:parse_product(fetch(STORE+"/products/"+s),s),slugs))
    if set(parse_collection(fetch(COLLECTION)))!=set(slugs):
        raise ValueError("Collection changed during read")
    result=snapshot({"products":[p for p in known.values() if p.get("design")]},live)
    if set(previous.get("observed_slugs",[]))-set(slugs):
        raise ValueError("Previously observed listing disappeared")
    if result["products"]==previous.get("products") and result["observed_slugs"]==previous.get("observed_slugs"):
        result["checked"]=previous["checked"]
    args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("Validated public snapshot:",len(result["products"]),"available of",len(slugs))
if __name__=="__main__":main()
