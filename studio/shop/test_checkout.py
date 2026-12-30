"""Offline tests. Uses only the local Studio fixture and its mock OTP issuer."""
import importlib.util
import json
import re
import unittest
from pathlib import Path

from vCard.tests.support import fixture
from vCard.model import Denied

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("vCard.shop", HERE / "checkout.py", submodule_search_locations=[str(HERE)])
shop = importlib.util.module_from_spec(spec)
spec.loader.exec_module(shop)

ADDRESS = dict(name="Sample User", street="24 Example Street", city="Trichy", state="Tamil Nadu", pin="620001")
PLAN = dict(id="t002", plan="business", years=3)
MIX = dict(items={"arch:027":1, "coral:001":2}, website=PLAN)
GOODS = dict(items={"arch:001":2})
WEB = dict(website=dict(id="t007", plan="individual", years=1))


def install(site):
    db = site.db
    site.db = shop.ShopStore(db.connect, db.cfg, db.issuer, mysql=False)
    site.db.assets = site.assets
    sql = (HERE / "orders.sql").read_text()
    sql = re.sub(r",\s*INDEX vc_shop_owner .*?\n", "\n", sql)
    with site.db.transaction() as q:
        q.execute(sql.split(" ENGINE=")[0])
        for stmt in (HERE / "operations.sql").read_text().split(";"):
            if stmt.strip():
                q.execute(stmt.split(" ENGINE=")[0])


class Checkout(unittest.TestCase):
    def setUp(self):
        import os
        self.tmp, self.site = fixture(HERE.parent / "api/vCard/tests/fixture.ddl", os.environ["VCARD_ASSETS"])
        self.addCleanup(self.tmp.cleanup)
        install(self.site)
        self.db = self.site.db
        self.new()

    def new(self):
        self.sid = self.db.mac("session",self.db.open_session()[0])

    def call(self, route, **data):
        return self.db.action(self.sid,route,data,"fixture")

    def begin(self, basket=MIX, **kw):
        approved = self.call("shop-quote",**basket)
        fields = dict(purpose="shop", review=approved["review"], mobile="9123456789", **basket)
        if basket.get("items"):
            fields["address"] = ADDRESS
        fields.update(kw)
        return self.call("begin",**fields)

    def finish(self, tx):
        reply = self.call("verify",otp="4821",ticket=tx["ticket"])
        self.sid = self.db.mac("session",reply.pop("_cookie"))
        return reply

    def test_storefront_approved_selections(self):
        import sys
        from unittest.mock import patch
        with patch.dict(sys.modules,{"vCard.shop":shop}):
            from vCard.shop import manager
        def window():
            return self.call('shop-window')['items']
        def prepare(mode,ids,rev=0,active=True):
            seed=next(p for p in shop.CATALOG['items'] if p['id']=='coral')
            data={k:seed[k] for k in ('name','detail','finish','price','category')}
            data.update(active=active,spotlight=dict(mode=mode,ids=ids))
            return manager.prepare(self.db,dict(resource='vcard-products',operation='update',
                expected_revision=rev,target_id='coral',changes=data))
        self.assertEqual(window()[0]['design'],max(shop.DESIGNS,key=int))
        for ids in ([],['bad'],['001','001'],list(shop.DESIGNS)[:7]):
            with self.assertRaisesRegex(Denied,'PROMO'):
                prepare('trending',ids)
        payload=prepare('trending',['002','001'])
        self.assertFalse(any(i.get('trending') for i in window()))
        manager.execute(self.db,payload,'approval1')
        self.assertEqual([(p['id'],p['design']) for p in window()[:2]],[('coral','002'),('coral','001')])
        self.assertTrue(window()[0]['trending'])
        manager.execute(self.db,prepare('off',[],1),'approval2')
        self.assertFalse(any(p['id']=='coral' for p in window()))
        manager.execute(self.db,prepare('trending',['001'],2,False),'approval3')
        self.assertFalse(any(p['id']=='coral' for p in window()))

    def test_totals(self):
        for data, subtotal, fee, tax in [(MIX,204700,5900,37908),(WEB,36500,0,6570),
                                        (GOODS,99800,5900,19026),({"items":{"arch:027":2,"coral:002":1}},114700,0,20646)]:
            bill = self.call("shop-quote",**data)["quote"]
            self.assertEqual((bill["subtotal"],bill["delivery"],bill["tax"],bill["total"]),
                             (subtotal,fee,tax,subtotal+fee+tax))

    def test_inclusive_website_prices(self):
        for key,term,gross in [('connect',2,19900),('showcase',1,39900),('business',1,69900)]:
            args = dict(website=dict(id='t007',plan=key,years=term))
            result = self.call('shop-quote',**args)['quote']
            self.assertEqual(result['total'],gross)
            mixed = self.call('shop-quote',**args,**GOODS)['quote']
            self.assertEqual(mixed['total'],gross+self.call('shop-quote',**GOODS)['quote']['total'])

    def test_stand_designs(self):
        designs = self.call("shop-catalog")["designs"]
        self.assertEqual(len(designs), 132)
        self.assertEqual(len({d["group"] for d in designs}), 15)
        self.assertEqual({d["id"] for d in designs}, {f"{n:03}" for n in range(1, 133)})
        for d in designs:
            self.assertEqual(set(d), {"id", "name", "group", "search"})
            self.assertNotIn("data:", json.dumps(d))
            line, = self.call("shop-quote", items={"arch:"+d["id"]:1})["quote"]["items"]
            self.assertEqual((line["design_id"], line["design_name"]), (d["id"], d["name"]))

            key, = self.call("shop-quote", items={"coral:"+d["id"]:1})["quote"]["items"]
            self.assertEqual((key["product_category"], key["shape"], key["design_id"]),
                             ("keys", "rectangle", d["id"]))
            self.assertEqual(key["name"], "QR Keychain · #"+d["id"]+" "+d["name"])

    def test_only_available_collections(self):
        products = self.call("shop-catalog")["items"]
        self.assertEqual({p["id"] for p in products}, {"arch", "coral", "pocket"})
        for p in products:
            if p["category"] != "cards":
                self.assertEqual(set(p), {"id","name","category","price"})
        for key in ("onyx:027","orbit:001","violet:001","orbit","onyx","violet"):
            with self.assertRaisesRegex(Denied, "CART"):
                self.call("shop-quote", items={key:1})
        old = self.call("shop-quote", items={"arch:001":1})
        with self.assertRaisesRegex(Denied,"REVIEW"):
            self.begin(dict(items={"coral:001":1}), review=old["review"])

    def test_stand_preview_scope(self):
        from zipfile import ZipFile
        from base64 import b64decode
        root = Path(self.tmp.name)
        self.db.assets = root / "assets"
        with ZipFile(root / shop.PACK, "w") as z:
            z.writestr("027L.webp", b"light")
            z.writestr("027D.webp", b"dark")
        with ZipFile(root / shop.KEY_PACK, "w") as z:
            z.writestr("027L.webp", b"key light")
            z.writestr("027D.webp", b"key dark")
        for light, expected in [("L",b"light"),("D",b"dark")]:
            key = self.call("shop-previews", ids=["027"], light=light, category="keys")
            self.assertEqual(b64decode(key["previews"]["027"].split(",")[1]), b"key "+expected)
            data = self.call("shop-previews", ids=["027"], light=light)
            self.assertEqual(list(data["previews"]), ["027"])
            self.assertEqual(b64decode(data["previews"]["027"].split(",")[1]), expected)
        for invalid in ["artwork", "cards", "../keys", "shop", [], {}, None]:
            with self.assertRaisesRegex(Denied, "DESIGN"):
                self.call("shop-previews", ids=["027"], light="L", category=invalid)
        for ids, light in [([], "L"), ([27], "D"), (["027"], "asset"), (["../027"], "L"),
                           (["133"], "D"), (["027"]*2, "L"), ([f"{i:03}" for i in range(1,14)], "L")]:
            with self.assertRaisesRegex(Denied,"DESIGN"):
                self.call("shop-previews", ids=ids, light=light)
        with self.assertRaisesRegex(Denied,"LOCKED"):
            self.db.action("invalid", "shop-previews", dict(ids=["027"], light="D"), "fixture")

    def test_invalid_stand_choices(self):
        self.db.issuer = lambda *args:self.fail("Unexpected OTP")
        for key in ("arch:000", "arch:1", "arch:001:D", "arch:", "coral:000", "pocket:012", "arch", "coral", "coral:027L", "arch:999"):
            with self.assertRaisesRegex(Denied,"DESIGN"):
                self.call("shop-quote", items={key:1})
        with self.assertRaisesRegex(Denied,"CART"):
            self.call("shop-quote", items={"arch:027":96,"arch:031":4})
        old=self.call("shop-quote", items={"arch:001":1})
        with self.assertRaisesRegex(Denied,"REVIEW"):
            self.begin(dict(items={"arch:002":1}), review=old["review"])

    def test_combined_order_only_once(self):
        op = self.begin()
        old = self.sid
        with self.assertRaisesRegex(Denied,"DENIED"):
            self.call("verify",otp="0000",ticket=op["ticket"])
        with self.assertRaisesRegex(Denied,"RESTART"):
            self.call("verify",otp="4821",ticket="old")
        self.assertEqual(self.call("me")["cards"],[])
        result = self.finish(op)
        card, = self.call("me")["cards"]
        self.assertEqual((card["plan"],card["years"],card["data"]["theme"],card["first_publish"]),
                         ("business",3,"t002",None))
        order, = self.call("shop-orders")["orders"]
        self.assertEqual((order["code"],order["quote"],order["receipt"]),(card["code"],op["quote"],result["receipt"]))
        self.assertNotIn("620001",json.dumps(order))
        with self.db.transaction() as q:
            row = q.one("SELECT * FROM vc_shop_orders")
            self.assertIsNone(row["quote_json"])
            self.assertNotIn("Example Street",row["delivery_box"])
            self.assertEqual(json.loads(self.db.delivery_box().decrypt(row["delivery_box"].encode()))["city"],"Trichy")
            self.assertEqual(q.one("SELECT COUNT(*) n FROM vc_orders")["n"],1)
        self.sid = old
        with self.assertRaisesRegex(Denied,"LOCKED"):
            self.finish(op)

    def test_goods_without_subscription_and_later_link(self):
        result = self.finish(self.begin(GOODS))
        self.assertIsNone(result["code"])
        self.assertEqual(self.call("me")["cards"],[])
        code = self.finish(self.begin(WEB,mobile=None))["code"]
        self.call("shop-link",receipt=result["receipt"],code=code)
        with self.assertRaises(Denied):
            self.call("shop-link",receipt=result["receipt"],code=code)
        linked = self.finish(self.begin(GOODS,mobile=None,link=code))
        self.assertEqual(linked["code"],code)
        self.assertEqual(len(self.call("me")["cards"]),1)
        self.assertEqual(len(self.call("shop-orders")["orders"]),3)
        self.new()
        with self.assertRaises(Denied):
            self.call("shop-orders")
        self.finish(self.begin(WEB,mobile="9212345678"))
        self.assertEqual(len(self.call("shop-orders")["orders"]),1)
        with self.assertRaises(Denied):
            self.begin(GOODS,link=code)

    def test_bad_input_never_issues_otp(self):
        self.db.issuer = lambda *args:self.fail("Unexpected OTP")
        for bad in [{},{"items":{"missing":1}},{"website":{}},{"website":dict(PLAN,years=2)}]+[
                dict(items={"arch:027":n}) for n in (0,100,True,-1,"1",1.2)]:
            with self.assertRaises(Denied):
                self.call("shop-quote",**bad)
        with self.assertRaisesRegex(Denied,"PIN"):
            self.begin(address=dict(ADDRESS,pin="020000"))
        with self.assertRaisesRegex(Denied,"ADDRESS"):
            self.begin(address=None)
        with self.assertRaisesRegex(Denied,"REVIEW"):
            self.begin(review=self.call("shop-quote",**WEB)["review"])
        with self.assertRaises(Denied):
            self.begin(link="8K2-M7X")
        with self.db.transaction() as q:
            q.execute("UPDATE vc_sessions SET claim_code='8K2M7X' WHERE sid=?",self.sid)
        with self.assertRaisesRegex(Denied,"PREPAID"):
            self.begin()

    def test_expiry_and_cancellation(self):
        op = self.begin()
        self.call("cancel")
        with self.assertRaises(Denied):
            self.finish(op)
        op = self.begin()
        self.db.clock=lambda:op["ends"]+1
        with self.assertRaises(Denied):
            self.finish(op)
        self.assertFalse(self.call("me")["logged"])

    def test_transaction_rolls_back_if_delivery_insert_fails(self):
        op = self.begin()
        with self.db.transaction() as q:
            q.execute("CREATE TRIGGER failure BEFORE INSERT ON vc_shop_orders BEGIN SELECT RAISE(ABORT,'fixture'); END")
        with self.assertRaisesRegex(Exception,"fixture"):
            self.finish(op)
        with self.db.transaction() as q:
            for name in ("vc_cards","vc_orders","vc_shop_orders","vc_accounts"):
                self.assertFalse(q.all("SELECT * FROM "+name))
        self.assertFalse(self.call("me")["logged"])
