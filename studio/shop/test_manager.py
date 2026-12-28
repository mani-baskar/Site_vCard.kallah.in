"""Run the vCard overlay tests with temporary orders. Never touches hosted data."""
import base64
import importlib
import json
import sys
import unittest
import uuid
from . import test_checkout as co
from vCard.model import Denied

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

    def test_catalogue(self):
        product = self.call("shop-catalog")["items"][0]
        values = {k: product[k] for k in ("name","category","price","finish","detail","active")}
        for bad in (True, -1, 0, 1.5, 1000001):
            with self.assertRaises(Denied):
                self.request(manager.PRODUCT,"violet",dict(values,price=bad))
        with self.assertRaisesRegex(Denied, "PHOTO"):
            self.request(manager.PRODUCT,"qr-new",dict(values,image="https://example.org"),op="create")
        art = base64.b64encode((co.HERE/"images/violet.webp").read_bytes()).decode()
        data = dict(values,name="New stand",price=347,image="data:image/webp;base64,"+art)
        self.change(self.request(manager.PRODUCT,"qr-new",data,op="create"))
        self.assertEqual(self.call("shop-quote",items={"qr-new":2})["quote"]["goods"],69400)
        self.change(self.request(manager.PRODUCT,"qr-new",dict(values,active=False),1))
        self.assertEqual(len(self.call("shop-catalog")["items"]),6)
        self.assertEqual(len(manager.read(self.db,"products",{})["items"]),7)
        with self.assertRaises(Denied):
            self.call("shop-quote",items={"qr-new":1})

    def test_receipt_after_reprice(self):
        self.finish(self.begin())
        review=self.call("shop-quote",**co.MIX)
        fields=dict(name="Test",category="stands",price=125,finish="Gloss",detail="Desk",active=True)
        request=self.request(manager.PRODUCT,"violet",fields)
        self.change(request)
        with self.assertRaisesRegex(Denied,"STALE_REVISION"):
            self.change(request)
        with self.assertRaisesRegex(Denied,"REVIEW"):
            self.begin(review=review["review"])
        self.assertEqual(self.call("shop-orders")["orders"][0]["quote"],review["quote"])
        self.assertEqual(self.call("shop-quote",items={"violet":1})["quote"]["goods"],12500)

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
            return next(x for x in self.call("shop-catalog")["items"] if x["id"]=="stand-set")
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
        seed=next(x for x in self.call("shop-catalog")["items"] if x["id"]=="violet")
        self.assertEqual((seed["image"],seed["gallery"]),("",[b]))
