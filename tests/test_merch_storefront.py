import sys
from pathlib import Path
import unittest
from copy import deepcopy
import json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from check_merch_storefront import parse_collection,parse_product,reconcile,STORE,ROOT
class PublicMerchTests(unittest.TestCase):
    def setUp(self):
        self.slug="second-draft-literary-writers-notebook"
        self.product={"@type":"Product","name":"Second Draft","brand":{"name":"JayTree Marketplace"},"mainEntityOfPage":{"@id":STORE+"/products/"+self.slug},"image":["https://imgproxy.fourthwall.dev/test/enc/test.jpg"],"offers":[{"url":STORE+"/products/"+self.slug+"?variant=1","priceCurrency":"USD","price":"16.99","availability":"https://schema.org/InStock"}]}
    def parse(self,p):
        return parse_product('<script type="application/ld+json">'+json.dumps(p)+'</script>',self.slug)
    def test_collection(self):
        self.assertEqual(parse_collection('<a class="tile" href="/products/test">x</a>'),["test"])
        for text in ("",'<a class="tile" href="/products/test">x</a><a href="?page=2">next</a>','<a class="tile" href="/products/test"></a><a class="tile" href="/products/test"></a>'):
            with self.assertRaises(ValueError):parse_collection(text)
    def test_variant_prices(self):
        p=deepcopy(self.product)
        self.assertEqual(self.parse(p)["price"],"$16.99")
        p["offers"].append(dict(p["offers"][0],price="19.99"))
        self.assertEqual(self.parse(p)["price"],"From $16.99")
        p["offers"][0]["availability"]="https://schema.org/OutOfStock"
        self.assertEqual(self.parse(p)["price"],"$19.99")
        p["offers"][1]["availability"]="https://schema.org/OutOfStock"
        self.assertIsNone(self.parse(p)["price"])
    def test_bad_identity_and_currency(self):
        p=deepcopy(self.product);p["offers"][0]["priceCurrency"]="EUR"
        with self.assertRaises(ValueError):self.parse(p)
        p=deepcopy(self.product);p["image"]=["https://example.com/x.jpg"]
        with self.assertRaises(ValueError):self.parse(p)
    def test_reconcile(self):
        old=json.loads((ROOT/"data/merch-catalog.json").read_text(encoding="utf-8"))
        live=[dict(p) for p in old["products"]]
        self.assertEqual(reconcile(old,live),[])
        live[0]["price"]="$1.00"
        self.assertEqual(reconcile(old,live)[0]["change"],"price")
        live.pop()
        self.assertIn("not_in_collection",[c["change"] for c in reconcile(old,live)])

    def test_verified_legacy_domain_and_reject_foreign_domain(self):
        p=deepcopy(self.product)
        p["mainEntityOfPage"]["@id"]="https://jaytree-marketplace-shop.fourthwall.com/products/"+self.slug
        p["offers"][0]["url"]=p["mainEntityOfPage"]["@id"]+"?variant=1"
        self.assertEqual(self.parse(p)["price"],"$16.99")
        p["offers"][0]["url"]="https://foreign.example/products/"+self.slug
        with self.assertRaises(ValueError):self.parse(p)
        p["offers"][0]["url"]=p["mainEntityOfPage"]["@id"]+"?variant=1"
        p["mainEntityOfPage"]["@id"]="https://foreign.example/products/"+self.slug
        with self.assertRaises(ValueError):self.parse(p)
