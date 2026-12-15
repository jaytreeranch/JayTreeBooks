import copy, json, sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from publish_merch_snapshot import snapshot, STORE
class SnapshotTests(unittest.TestCase):
    def setUp(self):
        self.old={"products":[{"slug":"old-mug","name":"Old — Literary Mug","category":"Mug","design":"Old","price":"$9.99","image":"https://cdn.fourthwall.com/customizations/test.png"}]}
        self.live=[{"slug":"old-mug","name":"Old — Literary Mug","price":"$10.99","image":"https://imgproxy.fourthwall.dev/test/enc/img.jpg"}]
    def test_changed_price_and_new_product(self):
        live=self.live+[dict(self.live[0],slug="new-hoodie",name="New Art — Crest Hoodie",price="From $24.99")]
        out=snapshot(self.old,live)
        self.assertEqual(out["schema"],1)
        self.assertEqual(out["store"],STORE)
        self.assertEqual(len(out["products"]),2)
        self.assertEqual(out["products"][0]["category"],"Hoodie")
        self.assertEqual(out["products"][1]["price"],"$10.99")
    def test_known_out_of_stock(self):
        live=[dict(self.live[0],price=None),dict(self.live[0],slug="new-mug",name="New — Literary Mug")]
        out=snapshot(self.old,live)
        self.assertEqual([x["slug"] for x in out["products"]],["new-mug"])
        self.assertIn("old-mug",out["observed_slugs"])
    def test_missing_duplicate_unknown_invalid(self):
        for live in ([], [dict(self.live[0],slug="new-mug")], self.live*2, self.live+[dict(self.live[0],slug="new",name="Unclassified")], [dict(self.live[0],image="https://evil.example/x.jpg")], [dict(self.live[0],price="free")], [dict(self.live[0],price=None)]):
            with self.assertRaises(ValueError):snapshot(self.old,live)
