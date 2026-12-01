import copy
import json
import sys
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from build_free_shopping_feed import build
from preview_shopping_audiobooks import candidates

class FeedGateTests(unittest.TestCase):
    def setUp(self):
        self.c=json.loads((ROOT/"data/storefront-catalog.json").read_text(encoding="utf-8-sig"))
        self.now=datetime(2026,11,24,17,tzinfo=timezone.utc)
        self.r=dict(checked_at=self.now.isoformat(),verified_domain="shop.jaytreebooks.com",
            tls_verified=True,merchant_claim_verified=True,free_listings_enabled=True,
            paid_destinations_disabled=True,policies_verified=True,products={})
        # Synthetic QA fixture only; not a real verification receipt.
        for b in candidates(self.c):
            self.r["products"][b["slug"]]=dict(desktop_pass=True,mobile_pass=True,checkout_pass=True,
                image_pass=True,digital_delivery_confirmed=True,identifiers_reviewed=True,
                price_usd="1.99",currency="USD",availability="in_stock",source_payhip_url=b["payhip_url"],
                link="https://shop.jaytreebooks.com/b/"+b["slug"],
                image_link="https://jaytreebooks.com/"+b["cover"],
                google_product_category="Media > Books > Audiobooks",identifiers={"exists":False})
    def test_only_free_and_six(self):
        rows=build(self.c,self.r,self.now)
        self.assertEqual(len(rows),6)
        self.assertEqual(len({r["id"] for r in rows}),6)
        for r in rows:
            self.assertNotIn("included_destination",r)
            self.assertEqual(set(r["excluded_destination"].split(",")), {"Shopping_ads","Display_ads","Local_inventory_ads","Free_local_listings"})
            self.assertEqual(r["shipping"],"US:::0 USD")
            self.assertEqual(r["gtin"],"")
    def test_tls_block(self):
        self.r["tls_verified"]=False
        with self.assertRaises(ValueError): build(self.c,self.r,self.now)
    def test_stale_block(self):
        self.r["checked_at"]=(self.now-timedelta(hours=25)).isoformat()
        with self.assertRaises(ValueError): build(self.c,self.r,self.now)
    def test_unverified_checkout(self):
        self.r["products"]["second-draft"]["checkout_pass"]=False
        with self.assertRaises(ValueError): build(self.c,self.r,self.now)
    def test_wrong_domain(self):
        self.r["products"]["second-draft"]["link"]="https://payhip.com/b/GejHn"
        with self.assertRaises(ValueError): build(self.c,self.r,self.now)
    def test_wrong_price(self):
        self.r["products"]["second-draft"]["price_usd"]="5.00"
        with self.assertRaises(ValueError): build(self.c,self.r,self.now)
    def test_unknown_identifiers(self):
        self.r["products"]["second-draft"]["identifiers"]={}
        with self.assertRaises(ValueError): build(self.c,self.r,self.now)
    def test_paid_destination_not_disabled(self):
        self.r["paid_destinations_disabled"]=False
        with self.assertRaises(ValueError): build(self.c,self.r,self.now)
    def test_duplicate_link(self):
        self.r["products"]["second-draft"]["link"]=self.r["products"]["the-hollow-year"]["link"]
        with self.assertRaises(ValueError): build(self.c,self.r,self.now)

    def test_review_mode_keeps_checkout_certification_strict(self):
        e=self.r["products"]["second-draft"]
        e["checkout_pass"]=False
        e["historical_coupon_checkout_pass"]=True
        e["live_buy_button_verified"]=True
        e["identifiers"]={"exists":False,"brand":"JayTree Books"}
        with self.assertRaises(ValueError): build(self.c,self.r,self.now)
        rows=build(self.c,self.r,self.now,initial_review=True)
        row=next(x for x in rows if x["id"]=="second-draft-vivian")
        self.assertEqual(row["identifier_exists"],"no")
        self.assertEqual(row["brand"],"JayTree Books")
        self.assertEqual(row["gtin"],"")
        e["live_buy_button_verified"]=False
        with self.assertRaises(ValueError): build(self.c,self.r,self.now,initial_review=True)

    def test_review_requires_completed_historical_order(self):
        e=self.r["products"]["second-draft"]
        e["checkout_pass"]=False
        e["live_buy_button_verified"]=True
        with self.assertRaises(ValueError): build(self.c,self.r,self.now,initial_review=True)