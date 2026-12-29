"""Run the vCard overlay tests with temporary orders. Never touches hosted data."""
import base64
import importlib
import json
import sys
import unittest
import uuid
from . import test_checkout as co
from pathlib import Path
from unittest.mock import patch
from vCard.stock import reserve
from vCard.model import Denied, ALPHABET

# The overlay packages checkout.py as vCard.shop.
sys.modules.setdefault("vCard.shop",co.shop)
manager = importlib.import_module("vCard.shop.manager")


class Operations(unittest.TestCase):
    setUp = co.Checkout.setUp
    new, call, begin, finish = co.Checkout.new, co.Checkout.call, co.Checkout.begin, co.Checkout.finish

    def request(self, name, key, changes, rev=0, op="update"):
        return manager.prepare(self.db, dict(resource=name, target_id=key, operation=op,
                               changes=changes, expected_revision=rev))

    def change(self, payload):
        key = str(uuid.uuid4())
        one = manager.execute(self.db,payload,key)
        self.assertEqual(manager.execute(self.db,payload,key),one)
        return one["revision"]

    def batch(self, extra=0):
        root = Path(self.tmp.name)
        codes = ["ABC-234", "ABC-235"]
        # Use only symbols from the visiting ID alphabet.
        codes += ["DEF2" + ALPHABET[i//32] + ALPHABET[i%32] for i in range(extra)]
        reserve(self.db, "trial", "business", 3, len(codes), root/"trial.csv", codes)
        home = patch.object(manager, "HOME", root)
        home.start()
        self.addCleanup(home.stop)
        return root/"trial.csv"

    def test_stand_search_and_web_separation(self):
        self.batch(21)
        purchased = self.finish(self.begin(co.WEB))["code"]
        first = manager.read(self.db, "stands", {})
        self.assertEqual(first["counts"], {"stock":23})
        self.assertTrue(first["more"])
        self.assertEqual(len(first["stands"]), 20)
        last = manager.read(self.db, "stands", dict(page=1))
        self.assertFalse(last["more"])
        self.assertEqual(len(last["stands"]), 3)
        for key in ("owner_id","key_mac","sale_ref","activation_key","mobile","draft"):
            self.assertNotIn(key, json.dumps(first))
        for term in ("abc-234","ABC234","abc 234"):
            rows = manager.read(self.db,"stands",dict(search=term))["stands"]
            self.assertEqual([r["code"] for r in rows], ["ABC-234"])
        self.assertEqual(len(manager.read(self.db,"stands",dict(search="abc-"))["stands"]),2)
        for term in ("%", "ABC-2_", "../x", "ABC-2345"):
            with self.assertRaises(Denied):
                manager.read(self.db,"stands",dict(search=term))
        for view in ("stand-detail","stand-key"):
            with self.assertRaisesRegex(Denied,"STAND_MISSING"):
                manager.read(self.db,view,dict(code=purchased))
        with self.assertRaisesRegex(Denied,"STAND_MISSING"):
            self.request(manager.STAND,purchased,dict(sale_ref="TEST-3"))

    def test_stand_plan_and_batch_integrity(self):
        batch = self.batch()
        reserve(self.db, "extra", "individual", 1, 1, batch.with_name("extra.csv"), ["ABC-236"])
        result = manager.read(self.db,"stands",dict(plan="individual",search="abc"))
        self.assertEqual([r["code"] for r in result["stands"]],["ABC-236"])
        self.assertEqual(result["counts"],{"stock":1})
        with self.assertRaises(Denied):
            manager.read(self.db,"stands",dict(plan="invalid"))
        with self.assertRaises(Denied):
            manager.read(self.db,"stand-key",dict(code="ABC234",batch="extra"))
        batch.write_text(batch.read_text().replace("business","individual"))
        with self.assertRaisesRegex(Denied,"KEY_OFFLINE"):
            manager.read(self.db,"stand-key",dict(code="ABC234"))

    def test_stand_sale_activation_and_owner(self):
        self.batch()
        code = "ABC-234"
        def detail():
            return manager.read(self.db,"stand-detail",dict(code=code))
        def reveal():
            return manager.read(self.db,"stand-key",dict(code=code))["activation_key"]
        self.assertTrue(detail()["can_reveal"])
        self.assertNotIn("activation_key",detail())
        key = reveal()
        with self.assertRaises(Denied):
            self.call("key",code=code,key=key)
        order = self.request(manager.STAND,"abc234",dict(sale_ref="TEST-1"))
        stale = self.request(manager.STAND,code,dict(sale_ref="TEST-2"))
        self.assertNotIn(key,json.dumps(order))
        self.assertEqual(detail()["state"],"stock")
        self.change(order)
        self.assertEqual(detail()["state"],"sold")
        self.assertEqual(detail()["sale_ref"],"TEST-1")
        self.assertTrue(reveal()==key)
        with self.assertRaisesRegex(Denied,"NOT_IN_STOCK"):
            self.change(stale)
        with self.assertRaisesRegex(Denied,"DUPLICATE_SALE"):
            self.request(manager.STAND,"ABC235",dict(sale_ref="TEST-1"))
        self.call("key",code=code,key=key)
        mobile = "9123456789"
        self.call("begin",purpose="claim",mobile=mobile)
        self.sid=self.db.mac("session", self.call("verify",otp="4821")["_cookie"])
        self.change(order)
        row = detail()
        self.assertEqual((row["state"],row["customer_mobile"]),("claimed",mobile))
        self.assertTrue(row["account_id"])
        self.assertIsNone(row["profile_name"])
        self.assertIsNone(row["first_publish"])
        self.assertFalse(row["can_reveal"])
        with self.assertRaisesRegex(Denied,"KEY_RETIRED"):
            reveal()
        self.call("save",code=code,revision=0,data=dict(name="Sample shop",theme="t001",phone="9987654321"))
        self.assertIsNone(detail()["profile_name"])
        self.call("publish",code=code,revision=1)
        self.assertEqual(detail()["profile_name"],"Sample shop")
        self.assertTrue(detail()["first_publish"])
        with self.db.transaction() as q:
            self.assertNotIn(mobile,q.one("SELECT mobile_box FROM vc_order_contacts")["mobile_box"])
            q.execute("DELETE FROM vc_order_contacts")
        self.assertIsNone(detail()["customer_mobile"])
        self.assertEqual(detail()["account_id"],row["account_id"])
        self.new()
        self.call("begin",purpose="login",mobile=mobile)
        self.sid=self.db.mac("session", self.call("verify",otp="4821")["_cookie"])
        self.assertEqual(detail()["customer_mobile"],mobile)
        self.assertNotIn(mobile,json.dumps(manager.read(self.db,"stands",dict(status="claimed"))))

    def test_stand_bad_export_and_void(self):
        batch = self.batch()
        args = dict(code="ABC234")
        for invalid in ("","a b","<tag>","A"*91):
            with self.assertRaises(Denied):
                self.request(manager.STAND,"ABC234",dict(sale_ref=invalid))
        contents = batch.read_text()
        batch.write_text(contents.replace("ABC-234","other").replace("ABC-235","ABC-234")
                         .replace("other","ABC-235"))
        for code in ("ABC234","ABC235"):
            with self.assertRaisesRegex(Denied,"KEY_OFFLINE"):
                manager.read(self.db,"stand-key",dict(code=code))
        batch.unlink()
        with self.assertRaisesRegex(Denied,"KEY_OFFLINE"):
            manager.read(self.db,"stand-key",args)
        with self.db.transaction() as q:
            q.execute("UPDATE vc_cards SET state='void' WHERE code='ABC234'")
        with self.assertRaisesRegex(Denied,"KEY_RETIRED"):
            manager.read(self.db,"stand-key",args)
        with self.assertRaisesRegex(Denied,"NOT_IN_STOCK"):
            self.request(manager.STAND,"ABC234",dict(sale_ref="TEST-1"))
        self.assertFalse(manager.read(self.db,"stand-detail",args)["can_reveal"])
        self.assertEqual(manager.read(self.db,"stands",dict(status="void"))["stands"][0]["code"],"ABC-234")

    def test_stand_reveal_budget(self):
        self.batch()
        for _ in range(12):
            manager.read(self.db,"stand-key",dict(code="ABC234"))
        with self.assertRaisesRegex(Denied,"WAIT"):
            manager.read(self.db,"stand-key",dict(code="ABC234"))
        self.assertEqual(manager.read(self.db,"stands",{})["counts"],{"stock":2})

    def test_catalogue(self):
        product = manager.read(self.db,"products",{})["items"][0]
        values = {k: product[k] for k in ("name","category","price","finish","detail","active")}
        for bad in (True, -1, 0, 1.5, 1000001):
            with self.assertRaises(Denied):
                self.request(manager.PRODUCT,"violet",dict(values,price=bad))
        with self.assertRaisesRegex(Denied, "PHOTO"):
            self.request(manager.PRODUCT,"qr-new",dict(values,image="https://example.org"),op="create")
        art = base64.b64encode((co.HERE/"images/violet.webp").read_bytes()).decode()
        data = dict(values,name="New stand",price=347,image="data:image/webp;base64,"+art)
        self.change(self.request(manager.PRODUCT,"qr-new",data,op="create"))
        with self.assertRaisesRegex(Denied,"CART"):
            self.call("shop-quote",items={"qr-new:001":2})
        # A new stand may be managed privately but cannot appear as a choice.
        self.assertFalse(any(p["id"]=="qr-new" for p in self.call("shop-catalog")["items"]))
        self.change(self.request(manager.PRODUCT,"qr-new",dict(values,active=False),1))
        self.assertEqual(len(self.call("shop-catalog")["items"]),3)
        self.assertEqual(len(manager.read(self.db,"products",{})["items"]),7)
        with self.assertRaises(Denied):
            self.call("shop-quote",items={"qr-new":1})

    def test_hiding_price_source_does_not_offer_another_model(self):
        for sku,category in [("arch","stands"),("coral","keys")]:
            fields=dict(name="Hidden",category=category,price=100,finish="Gloss",detail="Desk",active=False)
            self.change(self.request(manager.PRODUCT,sku,fields))
            self.assertFalse(any(p["category"]==category for p in self.call("shop-catalog")["items"]))
            with self.assertRaisesRegex(Denied,"CART"):
                self.call("shop-quote",items={sku+":027":1})

    def test_receipt_after_reprice(self):
        self.finish(self.begin())
        review=self.call("shop-quote",**co.MIX)
        fields=dict(name="Test",category="stands",price=125,finish="Gloss",detail="Desk",active=True)
        request=self.request(manager.PRODUCT,"arch",fields)
        self.change(request)
        with self.assertRaisesRegex(Denied,"STALE_REVISION"):
            self.change(request)
        with self.assertRaisesRegex(Denied,"REVIEW"):
            self.begin(review=review["review"])
        self.assertEqual(self.call("shop-orders")["orders"][0]["quote"],review["quote"])
        self.assertEqual(self.call("shop-quote",items={"arch:027":1})["quote"]["goods"],12500)

    def test_designs_survive_standalone_and_combined_checkout(self):
        for plan in (None, co.PLAN):
            basket = dict(items={"arch:027":2,"arch:001":1,"coral:027":1}, website=plan)
            tx = self.begin(basket)
            quote = tx["quote"]
            self.assertEqual(quote["goods"], 164600)
            self.assertEqual(quote["delivery"], 0)
            a,b,c = quote["items"]
            self.assertEqual([a["design_id"],b["design_id"]], ["001","027"])
            self.assertEqual(b["name"], "QR Stand · #027 Photographer")
            self.assertEqual(b["count"], 2)
            self.assertEqual(c["design_id"],"027")
            self.assertEqual(c["name"],"QR Keychain · #027 Photographer")
            self.assertEqual(c["shape"], "rectangle")
            self.assertEqual([b["product_category"],c["product_category"]],["stands","keys"])
            rid = self.finish(tx)["receipt"]
            detail = manager.read(self.db,"detail",dict(receipt=rid))
            self.assertEqual(detail["quote"], quote)
            for rows in (manager.read(self.db,"orders",{}), self.call("shop-orders")):
                row = next(x for x in rows["orders"] if x["receipt"] == rid)
                self.assertEqual(row["quote"],quote)

    def test_fulfilment(self):
        rid = self.finish(self.begin())["receipt"]
        self.finish(self.begin(co.GOODS,mobile=None))
        digital = self.finish(self.begin(co.WEB,mobile=None))["receipt"]
        orders=manager.read(self.db,"orders",{})
        self.assertEqual(orders["counts"],dict(new=2,digital=1))
        self.assertNotIn("620001",json.dumps(orders))
        self.assertEqual(manager.read(self.db,"detail",dict(receipt=rid))["address"]["pin"],"620001")
        self.assertNotIn("address",manager.read(self.db,"detail",dict(receipt=digital)))
        data = dict(state="dispatched", courier="Test courier", tracking="KW1234")
        with self.assertRaisesRegex(Denied,"NOT_FOUND"):
            self.request(manager.SHIPMENT,digital,data)
        for invalid in (dict(data,state="delivered"),dict(data,tracking=""),dict(data,courier="")):
            with self.assertRaises(Denied):
                self.request(manager.SHIPMENT,rid,invalid)
        rev = self.change(self.request(manager.SHIPMENT,rid,dict(state="packed",courier="",tracking="")))
        self.change(self.request(manager.SHIPMENT,rid,data,rev))
        before = manager.read(self.db,"orders",dict(status="dispatched",search="kw12"))["orders"]
        self.assertEqual([r["receipt"] for r in before],[rid])
        data.update(tracking="EX-011")
        self.change(self.request(manager.SHIPMENT,rid,data,2))
        self.change(self.request(manager.SHIPMENT,rid,dict(data,state="delivered"),3))
        with self.assertRaisesRegex(Denied,"TRANSITION"):
            self.request(manager.SHIPMENT,rid,data,4)
        hist=self.call("shop-orders")
        delivered=next(r for r in hist["orders"] if r["receipt"]==rid)
        self.assertEqual(delivered["shipment"]["state"],"delivered")
        self.assertEqual(delivered["shipment"]["tracking"],"EX-011")
        self.assertNotIn("620001",json.dumps(hist))
        self.new()
        self.finish(self.begin(co.WEB,mobile="9222222222"))
        self.assertNotIn("EX-011",json.dumps(self.call("shop-orders")))
        self.assertEqual(len(manager.read(self.db,"orders",dict(search="#"+rid[:10]))["orders"]),1)

    def test_customer_mobile(self):
        def contact(receipt):
            return manager.read(self.db,"detail",dict(receipt=receipt))["customer_mobile"]

        number = "9123456789"
        web = self.finish(self.begin(co.WEB))["receipt"]
        self.assertEqual(contact(web), number)
        with self.db.transaction() as q:
            sealed = q.one("SELECT mobile_box FROM vc_order_contacts")["mobile_box"]
            self.assertNotIn(number, sealed)
            q.execute("DELETE FROM vc_order_contacts")  # simulate a legacy digital receipt
        self.assertIsNone(contact(web))
        self.new()
        mixed = self.finish(self.begin(co.MIX,mobile="9222222222"))["receipt"]
        self.assertEqual(contact(mixed), "9222222222")
        self.assertIsNone(contact(web))
        with self.db.transaction() as q:
            q.execute("UPDATE vc_order_contacts SET mobile_box=?",sealed)
        self.assertIsNone(contact(mixed))  # an envelope copied from another owner
        with self.db.transaction() as q:
            q.execute("DELETE FROM vc_order_contacts")
        self.assertEqual(contact(mixed), "9222222222")  # legacy delivery fallback
        self.new()
        self.call("begin",purpose="login",mobile=number)
        self.assertIsNone(contact(web))
        self.call("verify",otp="4821")
        self.assertEqual(contact(web),number)
        rows = manager.read(self.db,"orders",{})["orders"]
        self.assertEqual({r["receipt"]:r["mobile_last4"] for r in rows},{web:"6789",mixed:"2222"})
        for phone in (number,"9222222222"):
            self.assertNotIn(phone,json.dumps(rows))

    def test_contact_only_after_order(self):
        number = "9123456789"
        self.call("begin",purpose="login",mobile=number)
        self.sid = self.db.mac("session",self.call("verify",otp="4821")["_cookie"])
        purchase = self.begin(co.GOODS,mobile=None)
        with self.db.transaction() as q:
            self.assertFalse(q.one("SELECT owner_id FROM vc_order_contacts"))
        rid = self.finish(purchase)["receipt"]
        self.assertEqual(manager.read(self.db,"detail",dict(receipt=rid))["customer_mobile"],number)
        history = self.call("shop-orders")
        self.assertNotIn(number,json.dumps(history))
        self.assertNotIn("mobile_last4",history["orders"][0])

    def test_mobile_order_history_and_numeric_tracking(self):
        def search(number, **filters):
            return manager.read(self.db,"orders",dict(search=number,**filters))
        first = "9123456789"
        other = "9222222222"
        receipts = {self.finish(self.begin(co.WEB))["receipt"],
                    self.finish(self.begin(co.MIX,mobile=None))["receipt"],
                    self.finish(self.begin(co.GOODS,mobile=None))["receipt"]}
        self.new()
        outsider = self.finish(self.begin(co.GOODS,mobile=other))["receipt"]
        self.change(self.request(manager.SHIPMENT,outsider,
                    dict(state="dispatched",courier="Carrier",tracking=first)))
        for query in (first,"+91 91234 56789","91-9123456789","09123456789","0091 (91234) 56789"):
            result = search(query)
            self.assertEqual({r["receipt"] for r in result["orders"]},receipts)
            self.assertEqual(result["counts"],dict(digital=1,new=2))
            self.assertNotIn(first,json.dumps(result))
        self.assertEqual(len(search(first,status="digital")["orders"]),1)
        self.assertEqual(search("#"+first)["orders"][0]["receipt"],outsider)
        self.assertEqual(search("9333333333")["orders"],[])
        self.assertEqual(search(other)["orders"][0]["receipt"],outsider)
        # The lookup still works for digital orders predating contact storage.
        with self.db.transaction() as q:
            q.execute("DELETE FROM vc_order_contacts")
        self.assertEqual(len(search(first)["orders"]),3)

    def test_mobile_pagination(self):
        receipt=self.finish(self.begin(co.WEB))["receipt"]
        with self.db.transaction() as q:
            for _ in range(21):
                q.execute("""INSERT INTO vc_orders
                             SELECT ?,owner_id,code,purpose,quote_json,approved FROM vc_orders WHERE receipt=?""",
                             uuid.uuid4().hex,receipt)
        pages=[manager.read(self.db,"orders",dict(search="9123456789",page=n)) for n in range(2)]
        self.assertEqual([(len(p["orders"]),p["more"]) for p in pages],[(20,True),(2,False)])
        self.assertEqual(len({r["receipt"] for p in pages for r in p["orders"]}),22)

    def test_photo_gallery_and_clips(self):
        import base64
        def asset(sku):
            return "data:image/webp;base64,"+base64.b64encode((co.HERE/"images"/(sku+".webp")).read_bytes()).decode()
        a,b = asset("violet"),asset("pocket")
        values = dict(name="Stand",category="stands",price=399,finish="Gloss",detail="Acrylic",active=True)
        clips = ["https://www.youtube.com/watch?v=abcd_12-xyz&list=abc",
                 "https://youtu.be/123456789AB?si=123","https://youtube.com/shorts/shorts12345"]
        for edits in (dict(photos=[]),dict(photos=[""]),dict(photos=[a,a]),
                      dict(photos=[a,b]*3),dict(photos=["https://example.org/stand"]),
                      dict(photos=[a],videos=clips*2),dict(photos=[a],videos=[clips[0],clips[0]]),
                      dict(photos=[a],videos=["https://www.youtube.com.evil.test/watch?v=abcd_12-xyz"]),
                      dict(photos=[a],videos=["javascript:alert(1)"])):
            with self.assertRaises(Denied):
                self.request(manager.PRODUCT,"stand-set",{**values,**edits},op="create")
        payload=self.request(manager.PRODUCT,"stand-set",dict(values,photos=[a,b],videos=clips),op="create")
        self.assertNotIn("base64",json.dumps(payload["changes"]))
        self.change(payload)
        def get():
            return next(x for x in manager.read(self.db,"products",{})["items"] if x["id"]=="stand-set")
        item=get()
        self.assertEqual(item["image"],a)
        self.assertEqual(item["gallery"],[b])
        self.assertEqual(item["youtube"],["abcd_12-xyz","123456789AB","shorts12345"])
        price=self.request(manager.PRODUCT,"stand-set",dict(values,price=429),1)
        self.assertNotIn("base64",json.dumps(price))
        self.change(price)
        self.assertEqual(get()["youtube"],item["youtube"])
        self.assertEqual(get()["gallery"],[b])
        self.change(self.request(manager.PRODUCT,"stand-set",dict(values,photos=[b],videos=[]),2))
        self.assertEqual((get()["image"],get()["gallery"],get()["youtube"]),(b,[],[]))
        self.change(self.request(manager.PRODUCT,"violet",dict(values,photos=[b,""])))
        self.change(self.request(manager.PRODUCT,"violet",dict(values,photos=["",b]),1))
        seed=next(x for x in manager.read(self.db,"products",{})["items"] if x["id"]=="violet")
        self.assertEqual((seed["image"],seed["gallery"]),("",[b]))
