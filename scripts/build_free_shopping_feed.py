"""Build an offline US free-listings feed only from a completed QA receipt.

No upload or account changes. Run from the existing website repo. Keep real
receipts and generated feeds on LAN storage, not in the public web tree.
"""
import argparse
import csv
import json
import re
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import urlsplit
from preview_shopping_audiobooks import candidates, ROOT

FIELDS = ("id", "title", "description", "link", "image_link", "availability",
          "price", "condition", "google_product_category", "identifier_exists",
          "gtin", "brand", "mpn", "shipping",
          "excluded_destination")
SHOP = "shop.jaytreebooks.com"

def secure_url(value, host=None):
    if not isinstance(value, str):
        raise ValueError("URL required")
    p = urlsplit(value)
    if p.scheme != "https" or not p.hostname or p.username or p.password or p.port not in (None, 443) or p.fragment:
        raise ValueError("Invalid secure URL")
    if host and p.hostname != host:
        raise ValueError("Wrong merchant domain")
    if not p.path.strip("/"):
        raise ValueError("Product-specific page required")
    return value

def build(catalog, receipt, now=None, *, initial_review=False):
    now = now or datetime.now(timezone.utc)
    stamp = datetime.fromisoformat(receipt["checked_at"].replace("Z", "+00:00"))
    if stamp.tzinfo is None or stamp > now or now-stamp > timedelta(hours=24):
        raise ValueError("QA receipt is not current")
    if receipt.get("verified_domain") != SHOP or any(receipt.get(k) is not True for k in
        ("tls_verified", "merchant_claim_verified", "free_listings_enabled",
         "paid_destinations_disabled", "policies_verified")):
        raise ValueError("Store/account checks incomplete")
    rows = candidates(catalog)
    evidence = receipt["products"]
    if set(evidence) != {b["slug"] for b in rows}:
        raise ValueError("Exactly six release records required")
    result = []
    for b in rows:
        e = evidence[b["slug"]]
        if any(e.get(k) is not True for k in ("desktop_pass", "mobile_pass",
                   "image_pass", "digital_delivery_confirmed", "identifiers_reviewed")):
            raise ValueError("Incomplete product checks: "+b["slug"])
        if e.get("checkout_pass") is not True and not (initial_review and e.get("historical_coupon_checkout_pass") is True and e.get("live_buy_button_verified") is True):
            raise ValueError("Current checkout incomplete: "+b["slug"])
        if e.get("price_usd") != b["audiobook_price_usd"] or e.get("currency") != "USD" or e.get("availability") != "in_stock":
            raise ValueError("Price/availability mismatch")
        if e.get("source_payhip_url") != b["payhip_url"]:
            raise ValueError("Wrong source product mapping")
        link = secure_url(e["link"], SHOP)
        image = secure_url(e["image_link"])
        if e.get("google_product_category") != "Media > Books > Audiobooks":
            raise ValueError("Category review required")
        upi = e["identifiers"]
        gtin, brand, mpn = (upi.get(k, "") for k in ("gtin", "brand", "mpn"))
        if upi.get("exists") is False and not any((gtin, mpn)):
            exists = "no"
        elif upi.get("exists") is True and ((gtin and re.fullmatch(r"[0-9]{8}|[0-9]{12,14}", gtin)) or (brand and mpn)):
            exists = "yes"
        else:
            raise ValueError("Identifier evidence incomplete")
        result.append(dict(id=b["slug"]+"-vivian",
            title=b["title"]+" - "+b["edition"]+" - Audiobook - Vivian Arlow",
            description=b["description"]+" Digital audiobook narrated by Vivian Arlow.",
            link=link,image_link=image,availability="in_stock",
            price=e["price_usd"]+" USD",condition="new",
            google_product_category=e["google_product_category"],
            identifier_exists=exists,gtin=gtin,brand=brand,mpn=mpn,
            shipping="US:::0 USD",
            excluded_destination="Shopping_ads,Display_ads,Local_inventory_ads,Free_local_listings"))
    if len({r["link"] for r in result}) != 6:
        raise ValueError("Duplicate landing pages")
    return result

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--receipt", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--initial-review", action="store_true", help="Initial Google review only; accepts documented completed historical purchase and current Buy Now evidence. Does not certify current checkout.")
    a = p.parse_args()
    out = a.output.resolve()
    if out.is_relative_to(ROOT.resolve()) or out.exists():
        p.error("Use a new path outside the website repository")
    data = json.loads((ROOT/"data/storefront-catalog.json").read_text(encoding="utf-8-sig"))
    rows = build(data,json.loads(a.receipt.read_text(encoding="utf-8-sig")),initial_review=a.initial_review)
    with out.open("x",encoding="utf-8",newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS,delimiter="\t")
        writer.writeheader()
        writer.writerows(rows)
    print("Six rows prepared locally; NOT submitted; initial review only" if a.initial_review else "Six rows prepared locally; NOT submitted")
if __name__ == "__main__":
    main()
